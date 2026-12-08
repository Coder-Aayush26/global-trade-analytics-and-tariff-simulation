"""
Real-Data Global Trade & Tariff ETL Pipeline
============================================
Populates PostgreSQL (`trade_db`) with real, up-to-date data for all economies:
  1. World Bank Countries API v2 -> `country` (~217 economies, preserving IDs 1..30)
  2. UN Comtrade Public / Subscription API v1 -> `trade_observation` (2023-2025+)
  3. CEPII BACI bulk CSV/ZIP archives -> `trade_observation` (200+ countries, HS4/HS6)
  4. World Bank WITS / UNCTAD TRAINS (API or CSV) -> `tariff_policy`

Uses Python standard library + psycopg2 + python-dotenv (no pandas/requests required).

Examples:
    # 1) Seed all ~217 countries from World Bank API
    python etl/ingest_real_data.py --sync-countries

    # 2) Pull recent annual UN Comtrade bilateral trade (free preview tier)
    python etl/ingest_real_data.py --comtrade --years 2023 2024 --reporters USA CHN DEU IND

    # 3) Load CEPII BACI bulk ZIP/CSV (aggregates HS6 -> HS4 by default)
    python etl/ingest_real_data.py --baci-file path/to/BACI_HS22_Y2024_V202601.zip --hs-digits 4

    # 4) Pull WITS/TRAINS MFN tariff rates for specific years
    python etl/ingest_real_data.py --wits-tariffs --years 2022 2023 --reporters USA IND BRA
"""

from __future__ import annotations

import argparse
import contextlib
import csv
import io
import json
import logging
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import psycopg2
from dotenv import load_dotenv
from psycopg2.extras import execute_values

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger("ingest_real_data")

DATABASE_URL = (
    os.getenv("DATABASE_URL_UNPOOLED")
    or os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/trade_db")
)

WORLDBANK_COUNTRIES_URL = "https://api.worldbank.org/v2/country?format=json&per_page=400"
COMTRADE_PREVIEW_URL = "https://comtradeapi.un.org/public/v1/preview/C/A/HS"
COMTRADE_DATA_URL = "https://comtradeapi.un.org/data/v1/get/C/A/HS"
COMTRADE_REPORTERS_URL = "https://comtradeapi.un.org/files/v1/app/reference/Reporters.json"
COMTRADE_PARTNERS_URL = "https://comtradeapi.un.org/files/v1/app/reference/partnerAreas.json"
WITS_TRN_COUNTRIES_URL = "https://wits.worldbank.org/API/V1/wits/datasource/trn/country/ALL"
WITS_TRN_API_TEMPLATE = (
    "https://wits.worldbank.org/API/V1/SDMX/V21/datasource/TRN/"
    "reporter/{reporter}/partner/{partner}/product/{product}/year/{year}/datatype/reported?format=JSON"
)
WITS_TRADESTATS_TARIFF_TEMPLATE = (
    "https://wits.worldbank.org/API/V1/SDMX/V21/datasource/tradestats-tariff/"
    "reporter/{reporter}/year/{year}/partner/wld/product/all/indicator/AHS-SMPL-AVRG?format=JSON"
)

ISO3_RE = re.compile(r"^[A-Z]{3}$")
ISO2_RE = re.compile(r"^[A-Z]{2}$")

# Common M49 overrides where UN Comtrade customs territory code differs from standard ISO-3166 numeric
M49_FALLBACK_ISO3: Dict[str, str] = {
    "842": "USA",
    "840": "USA",
    "156": "CHN",
    "251": "FRA",
    "250": "FRA",
    "276": "DEU",
    "392": "JPN",
    "826": "GBR",
    "699": "IND",
    "356": "IND",
    "076": "BRA",
    "124": "CAN",
    "410": "KOR",
    "036": "AUS",
    "484": "MEX",
    "381": "ITA",
    "380": "ITA",
    "724": "ESP",
    "528": "NLD",
    "682": "SAU",
    "702": "SGP",
    "704": "VNM",
    "360": "IDN",
    "757": "CHE",
    "756": "CHE",
    "792": "TUR",
    "710": "ZAF",
    "032": "ARG",
    "818": "EGY",
    "643": "RUS",
    "784": "ARE",
    "458": "MYS",
    "764": "THA",
    "616": "POL",
    "752": "SWE",
    "579": "NOR",
    "578": "NOR",
    "490": "TWN",
    "158": "TWN",
}


# ---------------------------------------------------------------------------
# Database Helpers
# ---------------------------------------------------------------------------
def get_conn(database_url: str = DATABASE_URL):
    dsn = database_url.strip()
    if dsn.startswith("postgres://"):
        dsn = "postgresql://" + dsn[len("postgres://"):]
    return psycopg2.connect(dsn)


def ensure_alive_conn(conn, database_url: str = DATABASE_URL):
    """Reconnect cleanly if a serverless Postgres connection (e.g. Neon) scaled to zero while fetching."""
    if conn is None:
        return get_conn(database_url)
    try:
        if getattr(conn, "closed", 0):
            return get_conn(database_url)
        cur = conn.cursor()
        cur.execute("SELECT 1")
        cur.close()
        return conn
    except psycopg2.Error:
        try:
            conn.close()
        except Exception:
            pass
        log.info("Database connection closed during fetch; reconnecting...")
        return get_conn(database_url)


def sync_sequences(cur) -> None:
    """Keep SERIAL sequences aligned with MAX(id) after explicit-ID seed scripts."""
    for table, pk in (
        ("country", "country_id"),
        ("product", "product_id"),
        ("data_source", "source_id"),
        ("ingestion_batch", "batch_id"),
        ("trade_observation", "trade_id"),
        ("tariff_policy", "tariff_policy_id"),
    ):
        cur.execute(
            f"SELECT setval(pg_get_serial_sequence('{table}', '{pk}'), "
            f"GREATEST(COALESCE((SELECT MAX({pk}) FROM {table}), 1), 1))"
        )


def ensure_data_source(
    cur,
    source_name: str,
    source_url: str,
    license_note: str,
    source_version: str,
) -> int:
    cur.execute("SELECT source_id FROM data_source WHERE source_name = %s LIMIT 1", (source_name,))
    row = cur.fetchone()
    if row:
        return int(row[0])
    cur.execute(
        """
        INSERT INTO data_source (source_name, source_url, retrieved_at, license_or_usage_note, source_version)
        VALUES (%s, %s, CURRENT_DATE, %s, %s)
        RETURNING source_id
        """,
        (source_name, source_url, license_note, source_version),
    )
    return int(cur.fetchone()[0])


def create_batch(cur, source_id: int, input_count: int) -> int:
    cur.execute(
        """
        INSERT INTO ingestion_batch (source_id, batch_status, input_record_count)
        VALUES (%s, 'RUNNING', %s)
        RETURNING batch_id
        """,
        (source_id, max(0, input_count)),
    )
    return int(cur.fetchone()[0])


def complete_batch(
    cur,
    batch_id: int,
    input_count: int,
    loaded: int,
    rejected: int,
    status: str = "COMPLETED",
    error_summary: Optional[str] = None,
) -> None:
    cur.execute(
        """
        UPDATE ingestion_batch
        SET completed_at = NOW(),
            batch_status = %s,
            input_record_count = %s,
            loaded_record_count = %s,
            rejected_record_count = %s,
            error_summary = %s
        WHERE batch_id = %s
        """,
        (status, input_count, loaded, rejected, error_summary, batch_id),
    )


def load_country_cache(cur) -> Dict[str, int]:
    cur.execute("SELECT iso3, country_id FROM country")
    return {iso3.upper(): int(cid) for iso3, cid in cur.fetchall()}


def load_product_cache(cur) -> Dict[Tuple[str, str], int]:
    cur.execute("SELECT hs_code, hs_version, product_id FROM product")
    return {(code.strip(), ver.strip()): int(pid) for code, ver, pid in cur.fetchall()}


def ensure_products(
    cur,
    product_cache: Dict[Tuple[str, str], int],
    needed: Iterable[Tuple[str, str, str]],
) -> None:
    """Upsert any missing (hs_code, hs_version, description) rows and update product_cache."""
    missing = []
    seen = set()
    for hs_code, hs_version, desc in needed:
        key = (hs_code.strip(), hs_version.strip())
        if not key[0] or key in product_cache or key in seen:
            continue
        seen.add(key)
        chapter = key[0][:2] if len(key[0]) >= 2 else key[0]
        missing.append((key[0], key[1], desc.strip() or f"HS {key[0]}", chapter))

    if not missing:
        return

    execute_values(
        cur,
        """
        INSERT INTO product (hs_code, hs_version, product_description, hs_chapter)
        VALUES %s
        ON CONFLICT (hs_code, hs_version) DO NOTHING
        """,
        missing,
        page_size=500,
    )
    product_cache.update(load_product_cache(cur))


# ---------------------------------------------------------------------------
# HTTP / JSON Helpers
# ---------------------------------------------------------------------------
def fetch_text(
    url: str,
    headers: Optional[Dict[str, str]] = None,
    timeout: int = 25,
    retries: int = 3,
) -> str:
    last_exc: Optional[Exception] = None
    for attempt in range(1, retries + 1):
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "GlobalTradeTariffSimulator-ETL/1.0",
                **(headers or {}),
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8-sig")
        except urllib.error.HTTPError as exc:
            body = ""
            try:
                body = exc.read().decode("utf-8", errors="ignore").strip()
            except Exception:
                pass
            if exc.code == 429 and attempt < retries:
                wait_s = 2.5 * attempt
                log.info("Rate-limited (HTTP 429); retrying in %.1fs (%d/%d)...", wait_s, attempt, retries)
                time.sleep(wait_s)
                last_exc = exc
                continue
            detail = f" — {body[:200]}" if body else ""
            raise urllib.error.HTTPError(exc.url, exc.code, f"{exc.reason}{detail}", exc.headers, None) from exc
    assert last_exc is not None
    raise last_exc


def fetch_json(url: str, headers: Optional[Dict[str, str]] = None, timeout: int = 25, retries: int = 3) -> Any:
    raw = fetch_text(url, headers={"Accept": "application/json", **(headers or {})}, timeout=timeout, retries=retries)
    return json.loads(raw)


# ---------------------------------------------------------------------------
# 1. World Bank Countries Sync
# ---------------------------------------------------------------------------
def parse_worldbank_countries(payload: Any) -> List[Tuple[str, Optional[str], str, Optional[str], Optional[str]]]:
    """
    Parse World Bank `/v2/country?format=json` payload into rows of:
      (iso3, iso2, country_name, region, income_group)
    Excludes regional aggregates (region.id == 'NA').
    """
    if not isinstance(payload, list) or len(payload) < 2 or not isinstance(payload[1], list):
        raise ValueError("Unexpected World Bank Countries API response shape")

    rows: List[Tuple[str, Optional[str], str, Optional[str], Optional[str]]] = []
    seen_iso3 = set()
    for item in payload[1]:
        iso3 = str(item.get("id") or "").strip().upper()
        region_obj = item.get("region") or {}
        region_id = str(region_obj.get("id") or "").strip().upper()
        if region_id == "NA" or not ISO3_RE.match(iso3):
            continue
        if iso3 in seen_iso3:
            continue
        seen_iso3.add(iso3)

        iso2_raw = str(item.get("iso2Code") or "").strip().upper()
        iso2 = iso2_raw if ISO2_RE.match(iso2_raw) else None
        name = str(item.get("name") or "").strip()[:200]
        if not name:
            continue
        region = str(region_obj.get("value") or "").strip()[:100] or None
        income_obj = item.get("incomeLevel") or {}
        income = str(income_obj.get("value") or "").strip()[:60] or None
        rows.append((iso3, iso2, name, region, income))

    return rows


def sync_worldbank_countries(
    conn,
    countries_json_path: Optional[str] = None,
    export_csv_path: Optional[str] = None,
    dry_run: bool = False,
) -> int:
    if countries_json_path:
        log.info("Loading World Bank countries JSON from %s", countries_json_path)
        payload = json.loads(Path(countries_json_path).read_text(encoding="utf-8-sig"))
    else:
        log.info("Fetching all economies from World Bank API: %s", WORLDBANK_COUNTRIES_URL)
        payload = fetch_json(WORLDBANK_COUNTRIES_URL)

    rows = parse_worldbank_countries(payload)
    log.info("Parsed %d sovereign economies from World Bank payload", len(rows))

    if dry_run:
        log.info("[DRY RUN] First 5 economies: %s", rows[:5])
        return len(rows)

    cur = conn.cursor()
    sync_sequences(cur)
    execute_values(
        cur,
        """
        INSERT INTO country (iso3, iso2, country_name, region, income_group)
        VALUES %s
        ON CONFLICT (iso3) DO UPDATE SET
            iso2 = COALESCE(EXCLUDED.iso2, country.iso2),
            country_name = EXCLUDED.country_name,
            region = COALESCE(EXCLUDED.region, country.region),
            income_group = COALESCE(EXCLUDED.income_group, country.income_group),
            updated_at = NOW()
        """,
        rows,
        page_size=250,
    )
    sync_sequences(cur)
    conn.commit()

    if export_csv_path:
        cur.execute(
            "SELECT country_id, iso3, iso2, country_name, region, income_group "
            "FROM country ORDER BY country_id"
        )
        db_rows = cur.fetchall()
        with open(export_csv_path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(["country_id", "iso3", "iso2", "country_name", "region", "income_group"])
            writer.writerows(db_rows)
        log.info("Exported %d countries to %s", len(db_rows), export_csv_path)

    cur.close()
    return len(rows)


# ---------------------------------------------------------------------------
# 2. UN Comtrade API v1 Ingestion
# ---------------------------------------------------------------------------
def build_comtrade_m49_map(reference_payload: Any) -> Dict[str, str]:
    """Extract {numeric_code_str: ISO3} from UN Comtrade Reporters.json / partnerAreas.json."""
    mapping = dict(M49_FALLBACK_ISO3)
    items = reference_payload.get("results") if isinstance(reference_payload, dict) else reference_payload
    if not isinstance(items, list):
        return mapping
    for item in items:
        code_id = item.get("id")
        iso3 = str(item.get("iso3") or "").strip().upper()
        if code_id is not None and ISO3_RE.match(iso3):
            key = str(code_id).strip()
            mapping[key] = iso3
            if key.isdigit():
                mapping[key.zfill(3)] = iso3
    return mapping


def parse_comtrade_records(
    records: Sequence[Dict[str, Any]],
    m49_to_iso3: Dict[str, str],
    hs_version: str = "HS2022",
) -> Tuple[List[Dict[str, Any]], int]:
    """
    Normalize UN Comtrade API v1 data rows into trade_observation dicts.
    Filters out World aggregates (partnerCode=0) and non-total transport/partner2 breakdowns.
    """
    parsed: List[Dict[str, Any]] = []
    skipped = 0
    for rec in records:
        partner2 = rec.get("partner2Code")
        if partner2 not in (None, 0, "0"):
            continue
        mot = rec.get("motCode")
        if mot not in (None, 0, "0"):
            continue
        customs = rec.get("customsCode")
        if customs not in (None, "", "C00"):
            continue

        flow_code = str(rec.get("flowCode") or "").strip().upper()
        if flow_code in ("M", "IMPORT"):
            flow = "IMPORT"
        elif flow_code in ("X", "EXPORT"):
            flow = "EXPORT"
        else:
            continue

        rep_iso3 = str(rec.get("reporterISO") or "").strip().upper()
        if not ISO3_RE.match(rep_iso3):
            rep_code = str(rec.get("reporterCode") or "").strip()
            rep_iso3 = m49_to_iso3.get(rep_code) or m49_to_iso3.get(rep_code.zfill(3), "")

        par_code_raw = rec.get("partnerCode")
        if par_code_raw in (None, 0, "0"):
            continue
        par_iso3 = str(rec.get("partnerISO") or "").strip().upper()
        if not ISO3_RE.match(par_iso3):
            par_code = str(par_code_raw).strip()
            par_iso3 = m49_to_iso3.get(par_code) or m49_to_iso3.get(par_code.zfill(3), "")

        if not ISO3_RE.match(rep_iso3) or not ISO3_RE.match(par_iso3) or rep_iso3 == par_iso3:
            skipped += 1
            continue

        hs_code = str(rec.get("cmdCode") or "").strip()
        if not hs_code or hs_code.upper() == "TOTAL":
            skipped += 1
            continue

        try:
            period_year = int(str(rec.get("period") or "")[:4])
            val = float(rec.get("primaryValue"))
            if val < 0:
                raise ValueError("negative trade value")
        except (TypeError, ValueError):
            skipped += 1
            continue

        qty = rec.get("qty")
        net_wgt = rec.get("netWgt")
        parsed.append({
            "reporter_iso3": rep_iso3,
            "partner_iso3": par_iso3,
            "hs_code": hs_code,
            "hs_version": hs_version,
            "hs_desc": str(rec.get("cmdDesc") or f"HS {hs_code}"),
            "period_year": period_year,
            "flow_direction": flow,
            "trade_value_usd": val,
            "quantity": float(qty) if qty not in (None, "") else None,
            "quantity_unit": str(rec.get("qtyUnitAbbr") or "").strip()[:50] or None,
            "net_weight_kg": float(net_wgt) if net_wgt not in (None, "") else None,
        })
    return parsed, skipped


def insert_trade_records(
    conn,
    records: Sequence[Dict[str, Any]],
    source_name: str,
    source_url: str,
    license_note: str,
    source_version: str,
    skipped_pre: int = 0,
    dry_run: bool = False,
    database_url: str = DATABASE_URL,
) -> Tuple[int, int]:
    if dry_run:
        log.info("[DRY RUN] Parsed %d valid trade rows (%d skipped)", len(records), skipped_pre)
        if records:
            log.info("[DRY RUN] Sample row: %s", records[0])
        return len(records), skipped_pre

    conn = ensure_alive_conn(conn, database_url)
    cur = conn.cursor()
    sync_sequences(cur)
    source_id = ensure_data_source(cur, source_name, source_url, license_note, source_version)
    batch_id = create_batch(cur, source_id, len(records) + skipped_pre)
    conn.commit()

    country_cache = load_country_cache(cur)
    product_cache = load_product_cache(cur)

    ensure_products(
        cur,
        product_cache,
        ((r["hs_code"], r["hs_version"], r.get("hs_desc") or f"HS {r['hs_code']}") for r in records),
    )

    dedup: Dict[Tuple[int, int, int, int, str], Tuple[Any, ...]] = {}
    rejected = skipped_pre

    for r in records:
        rep_id = country_cache.get(r["reporter_iso3"])
        par_id = country_cache.get(r["partner_iso3"])
        prod_id = product_cache.get((r["hs_code"], r["hs_version"]))
        if not rep_id or not par_id or not prod_id or rep_id == par_id:
            rejected += 1
            continue

        key = (rep_id, par_id, prod_id, int(r["period_year"]), r["flow_direction"])
        existing = dedup.get(key)
        if existing is None:
            dedup[key] = (
                rep_id,
                par_id,
                prod_id,
                int(r["period_year"]),
                r["flow_direction"],
                float(r["trade_value_usd"]),
                r.get("quantity"),
                r.get("quantity_unit"),
                r.get("net_weight_kg"),
                source_id,
                batch_id,
            )
        else:
            # Aggregate if multiple sub-lines map to the same HS heading
            prev_val = existing[5]
            prev_qty = existing[6]
            prev_wgt = existing[8]
            add_qty = r.get("quantity")
            add_wgt = r.get("net_weight_kg")
            dedup[key] = (
                rep_id,
                par_id,
                prod_id,
                int(r["period_year"]),
                r["flow_direction"],
                prev_val + float(r["trade_value_usd"]),
                (prev_qty + add_qty) if (prev_qty is not None and add_qty is not None) else (prev_qty or add_qty),
                existing[7] or r.get("quantity_unit"),
                (prev_wgt + add_wgt) if (prev_wgt is not None and add_wgt is not None) else (prev_wgt or add_wgt),
                source_id,
                batch_id,
            )

    rows = list(dedup.values())
    loaded = 0
    chunk_size = 2000
    for idx in range(0, len(rows), chunk_size):
        chunk = rows[idx : idx + chunk_size]
        execute_values(
            cur,
            """
            INSERT INTO trade_observation
                (reporter_country_id, partner_country_id, product_id,
                 period_year, flow_direction, trade_value_usd,
                 quantity, quantity_unit, net_weight_kg, source_id, batch_id)
            VALUES %s
            ON CONFLICT ON CONSTRAINT uq_trade_observation DO NOTHING
            """,
            chunk,
            page_size=1000,
        )
        loaded += max(0, cur.rowcount)

    already_existing = max(0, len(rows) - loaded)
    if already_existing:
        log.info("  Skipped %d duplicate/already-loaded bilateral rows", already_existing)
    complete_batch(cur, batch_id, len(records) + skipped_pre, loaded, rejected)
    conn.commit()
    cur.close()
    return loaded, rejected


def ingest_comtrade(
    conn,
    years: Sequence[int],
    reporters: Sequence[str],
    hs_codes: Sequence[str],
    hs_version: str = "HS2022",
    api_key: Optional[str] = None,
    comtrade_file: Optional[str] = None,
    max_requests: int = 50,
    hs_batch_size: int = 5,
    delay_sec: float = 1.25,
    dry_run: bool = False,
    database_url: str = DATABASE_URL,
) -> Tuple[int, int]:
    m49_to_iso3 = dict(M49_FALLBACK_ISO3)
    if not comtrade_file:
        try:
            m49_to_iso3.update(build_comtrade_m49_map(fetch_json(COMTRADE_REPORTERS_URL)))
            m49_to_iso3.update(build_comtrade_m49_map(fetch_json(COMTRADE_PARTNERS_URL)))
        except Exception as exc:
            log.warning("Could not fetch Comtrade reference tables (%s); using built-in M49 map", exc)

    iso3_to_m49: Dict[str, str] = {}
    for m49, iso3 in m49_to_iso3.items():
        if m49.isdigit() and iso3 not in iso3_to_m49:
            iso3_to_m49[iso3] = str(int(m49))

    if comtrade_file:
        raw_payload = json.loads(Path(comtrade_file).read_text(encoding="utf-8-sig"))
        raw_records = raw_payload.get("data", raw_payload if isinstance(raw_payload, list) else [])
        parsed, skipped = parse_comtrade_records(raw_records, m49_to_iso3, hs_version=hs_version)
        return insert_trade_records(
            conn,
            parsed,
            source_name="UN Comtrade",
            source_url="https://comtradeapi.un.org/",
            license_note="UN International Merchandise Trade Statistics (API v1)",
            source_version=f"Comtrade_v1_{hs_version}",
            skipped_pre=skipped,
            dry_run=dry_run,
            database_url=database_url,
        )

    base_url = COMTRADE_DATA_URL if api_key else COMTRADE_PREVIEW_URL
    headers = {"Ocp-Apim-Subscription-Key": api_key} if api_key else {}
    effective_batch = len(hs_codes) if api_key else max(1, hs_batch_size)
    hs_chunks = [hs_codes[i : i + effective_batch] for i in range(0, len(hs_codes), effective_batch)] or [list(hs_codes)]

    all_parsed: List[Dict[str, Any]] = []
    total_skipped = 0
    req_count = 0

    for rep_iso3 in reporters:
        rep_code = iso3_to_m49.get(rep_iso3.upper())
        if not rep_code:
            log.warning("No M49 code mapped for reporter %s; skipping", rep_iso3)
            continue
        for yr in years:
            for hs_chunk in hs_chunks:
                if req_count >= max_requests:
                    log.warning("Reached --max-requests=%d cap; stopping Comtrade queries early", max_requests)
                    break
                params = urllib.parse.urlencode({
                    "reporterCode": rep_code,
                    "period": str(yr),
                    "cmdCode": ",".join(hs_chunk),
                    "flowCode": "M,X",
                    "motCode": "0",
                    "partner2Code": "0",
                    "customsCode": "C00",
                    "maxRecords": "100000" if api_key else "500",
                })
                url = f"{base_url}?{params}"
                req_count += 1
                log.info(
                    "[%d/%d] Querying UN Comtrade for %s (%s, HS=%s)...",
                    req_count, max_requests, rep_iso3, yr, ",".join(hs_chunk),
                )
                try:
                    resp = fetch_json(url, headers=headers)
                    data_rows = resp.get("data") or []
                    parsed, skipped = parse_comtrade_records(data_rows, m49_to_iso3, hs_version=hs_version)
                    all_parsed.extend(parsed)
                    total_skipped += skipped
                    log.info("  -> received %d raw rows, parsed %d bilateral flows", len(data_rows), len(parsed))
                except urllib.error.HTTPError as exc:
                    log.warning("  -> HTTP %s for %s (%s): %s", exc.code, rep_iso3, yr, exc.reason)
                except Exception as exc:
                    log.warning("  -> Failed for %s (%s): %s", rep_iso3, yr, exc)
                if delay_sec > 0:
                    time.sleep(delay_sec)
            if req_count >= max_requests:
                break
        if req_count >= max_requests:
            break

    return insert_trade_records(
        conn,
        all_parsed,
        source_name="UN Comtrade",
        source_url="https://comtradeapi.un.org/",
        license_note="UN International Merchandise Trade Statistics (API v1)",
        source_version=f"Comtrade_v1_{'_'.join(map(str, years))}",
        skipped_pre=total_skipped,
        dry_run=dry_run,
        database_url=database_url,
    )


# ---------------------------------------------------------------------------
# 3. CEPII BACI Bulk CSV / ZIP Ingestion
# ---------------------------------------------------------------------------
@contextlib.contextmanager
def _open_csv_stream(path: Path, inner_prefix: str = "BACI_"):
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path, "r") as zf:
            candidates = [n for n in zf.namelist() if n.lower().endswith(".csv") and inner_prefix.lower() in n.lower()]
            if not candidates:
                candidates = [n for n in zf.namelist() if n.lower().endswith(".csv") and "country" not in n.lower() and "product" not in n.lower()]
            if not candidates:
                raise FileNotFoundError(f"No BACI data CSV found inside {path}")
            log.info("Reading %s from archive %s", candidates[0], path.name)
            with zf.open(candidates[0], "r") as raw_fh:
                yield io.TextIOWrapper(raw_fh, encoding="utf-8-sig", newline="")
    else:
        with open(path, "r", encoding="utf-8-sig", newline="") as fh:
            yield fh


def load_baci_country_map(baci_path: Path, countries_csv: Optional[str]) -> Dict[str, str]:
    mapping = dict(M49_FALLBACK_ISO3)
    if countries_csv:
        with open(countries_csv, "r", encoding="utf-8-sig", newline="") as fh:
            for row in csv.DictReader(fh):
                code = str(row.get("country_code") or "").strip()
                iso3 = str(row.get("country_iso3") or "").strip().upper()
                if code and ISO3_RE.match(iso3):
                    mapping[code] = iso3
                    if code.isdigit():
                        mapping[code.zfill(3)] = iso3
        return mapping

    if baci_path.suffix.lower() == ".zip":
        with zipfile.ZipFile(baci_path, "r") as zf:
            cc = [n for n in zf.namelist() if "country_codes" in n.lower() and n.lower().endswith(".csv")]
            if cc:
                with io.TextIOWrapper(zf.open(cc[0], "r"), encoding="utf-8-sig", newline="") as fh:
                    for row in csv.DictReader(fh):
                        code = str(row.get("country_code") or "").strip()
                        iso3 = str(row.get("country_iso3") or "").strip().upper()
                        if code and ISO3_RE.match(iso3):
                            mapping[code] = iso3
                            if code.isdigit():
                                mapping[code.zfill(3)] = iso3
    return mapping


def load_baci_product_map(baci_path: Path, products_csv: Optional[str]) -> Dict[str, str]:
    descriptions: Dict[str, str] = {}
    if products_csv:
        with open(products_csv, "r", encoding="utf-8-sig", newline="") as fh:
            for row in csv.DictReader(fh):
                code = str(row.get("code") or "").strip()
                desc = str(row.get("description") or "").strip()
                if code and desc:
                    descriptions[code] = desc
        return descriptions

    if baci_path.suffix.lower() == ".zip":
        with zipfile.ZipFile(baci_path, "r") as zf:
            pc = [n for n in zf.namelist() if "product_codes" in n.lower() and n.lower().endswith(".csv")]
            if pc:
                with io.TextIOWrapper(zf.open(pc[0], "r"), encoding="utf-8-sig", newline="") as fh:
                    for row in csv.DictReader(fh):
                        code = str(row.get("code") or "").strip()
                        desc = str(row.get("description") or "").strip()
                        if code and desc:
                            descriptions[code] = desc
    return descriptions


def resolve_baci_file(baci_file: str) -> Optional[Path]:
    """Resolve explicit BACI file path or auto-discover BACI_*.zip/.csv inside data/."""
    if baci_file.strip().lower() == "auto":
        data_dir = Path(__file__).resolve().parent.parent / "data"
        matches = sorted(list(data_dir.glob("BACI_*.zip")) + list(data_dir.glob("BACI_*.csv")))
        if not matches:
            log.error(
                "No BACI_*.zip or BACI_*.csv found in %s. "
                "Download BACI from http://www.cepii.fr/CEPII/en/bdd_modele/bdd_modele.asp?id=1 "
                "into data/ (or use --comtrade for live UN Comtrade API data).",
                data_dir,
            )
            return None
        log.info("Auto-detected BACI dataset: %s", matches[-1])
        return matches[-1]

    path = Path(baci_file)
    if not path.exists():
        log.error(
            "BACI file not found: %s. Replace the placeholder path with your downloaded CEPII BACI .zip/.csv "
            "(downloaded from http://www.cepii.fr/CEPII/en/bdd_modele/bdd_modele.asp?id=1) "
            "or pass --baci-file auto if placed in data/.",
            baci_file,
        )
        return None
    return path


def ingest_baci(
    conn,
    baci_file: str,
    baci_countries: Optional[str] = None,
    baci_products: Optional[str] = None,
    hs_digits: int = 4,
    hs_version: str = "HS2022",
    years_filter: Optional[Sequence[int]] = None,
    both_flows: bool = True,
    min_value_usd: float = 0.0,
    dry_run: bool = False,
    database_url: str = DATABASE_URL,
) -> Tuple[int, int]:
    """
    Parse and load a CEPII BACI dataset CSV/ZIP (columns: t, i, j, k, v, q).
    Note: BACI `v` is in thousands of current USD and `q` is in metric tons.
    """
    path = resolve_baci_file(baci_file)
    if path is None:
        return 0, 0
    country_map = load_baci_country_map(path, baci_countries)
    product_map = load_baci_product_map(path, baci_products)
    yr_set = set(years_filter) if years_filter else None

    # Aggregate in memory across HS6 -> HS4/HS6 so duplicate lines combine cleanly
    aggregated: Dict[Tuple[str, str, str, int, str], List[Any]] = {}
    skipped = 0

    with _open_csv_stream(path) as stream:
        reader = csv.DictReader(stream)
        for row in reader:
            try:
                year = int(str(row["t"]).strip())
                if yr_set and year not in yr_set:
                    continue
                exp_code = str(row["i"]).strip()
                imp_code = str(row["j"]).strip()
                exp_iso3 = country_map.get(exp_code) or country_map.get(exp_code.zfill(3), "")
                imp_iso3 = country_map.get(imp_code) or country_map.get(imp_code.zfill(3), "")
                if not ISO3_RE.match(exp_iso3) or not ISO3_RE.match(imp_iso3) or exp_iso3 == imp_iso3:
                    skipped += 1
                    continue

                raw_k = str(row["k"]).strip().zfill(6)
                hs_code = raw_k[:hs_digits]
                val_usd = float(row["v"]) * 1000.0
                if val_usd < min_value_usd:
                    continue

                q_raw = str(row.get("q") or "").strip()
                qty_tons = float(q_raw) if q_raw and q_raw.upper() != "NA" else None
                net_kg = qty_tons * 1000.0 if qty_tons is not None else None
                desc = product_map.get(raw_k) if hs_digits == 6 else product_map.get(hs_code, f"HS {hs_code}")

                flow_pairs = [(exp_iso3, imp_iso3, "EXPORT")]
                if both_flows:
                    flow_pairs.append((imp_iso3, exp_iso3, "IMPORT"))

                for rep, par, flow in flow_pairs:
                    key = (rep, par, hs_code, year, flow)
                    acc = aggregated.get(key)
                    if acc is None:
                        aggregated[key] = [val_usd, qty_tons or 0.0, net_kg or 0.0, qty_tons is not None, desc]
                    else:
                        acc[0] += val_usd
                        if qty_tons is not None:
                            acc[1] += qty_tons
                            acc[2] += net_kg or 0.0
                            acc[3] = True
            except (KeyError, ValueError):
                skipped += 1

    records = [
        {
            "reporter_iso3": rep,
            "partner_iso3": par,
            "hs_code": hs_code,
            "hs_version": hs_version,
            "hs_desc": vals[4],
            "period_year": year,
            "flow_direction": flow,
            "trade_value_usd": vals[0],
            "quantity": vals[1] if vals[3] else None,
            "quantity_unit": "tonnes" if vals[3] else None,
            "net_weight_kg": vals[2] if vals[3] else None,
        }
        for (rep, par, hs_code, year, flow), vals in aggregated.items()
    ]

    return insert_trade_records(
        conn,
        records,
        source_name="CEPII BACI",
        source_url="http://www.cepii.fr/CEPII/en/bdd_modele/bdd_modele.asp?id=1",
        license_note="Etalab Open Licence 2.0 — CEPII BACI harmonized bilateral trade",
        source_version=f"BACI_{hs_version}_HS{hs_digits}",
        skipped_pre=skipped,
        dry_run=dry_run,
        database_url=database_url,
    )


# ---------------------------------------------------------------------------
# 4. World Bank WITS / UNCTAD TRAINS Tariff Ingestion
# ---------------------------------------------------------------------------
def parse_wits_countries_xml(xml_text: str) -> Tuple[Dict[str, str], Dict[str, str]]:
    """
    Parse WITS `trn/country/ALL` XML into:
      (iso3_to_wits_num, wits_num_to_iso3)
    """
    iso3_to_num: Dict[str, str] = {}
    num_to_iso3: Dict[str, str] = dict(M49_FALLBACK_ISO3)
    root = ET.fromstring(xml_text)
    for elem in root.iter():
        if not elem.tag.lower().endswith("country"):
            continue
        code = ""
        iso3 = ""
        is_group = "N"
        for child in elem:
            t = child.tag.lower()
            txt = (child.text or "").strip()
            if t.endswith("countrycode"):
                code = txt
            elif t.endswith("iso3code"):
                iso3 = txt.upper()
            elif t.endswith("isgroup"):
                is_group = txt.upper()
        if is_group != "Y" and code and ISO3_RE.match(iso3):
            norm_code = code.zfill(3) if code.isdigit() else code
            iso3_to_num[iso3] = norm_code
            num_to_iso3[code] = iso3
            num_to_iso3[norm_code] = iso3
    return iso3_to_num, num_to_iso3


def _build_wits_country_maps() -> Tuple[Dict[str, str], Dict[str, str]]:
    iso3_to_num: Dict[str, str] = {}
    num_to_iso3: Dict[str, str] = dict(M49_FALLBACK_ISO3)
    for m49, iso3 in M49_FALLBACK_ISO3.items():
        if m49.isdigit() and iso3 not in iso3_to_num:
            iso3_to_num[iso3] = m49.zfill(3)
    try:
        xml_text = fetch_text(WITS_TRN_COUNTRIES_URL)
        live_iso3_to_num, live_num_to_iso3 = parse_wits_countries_xml(xml_text)
        iso3_to_num.update(live_iso3_to_num)
        num_to_iso3.update(live_num_to_iso3)
    except Exception as exc:
        log.warning("Could not fetch WITS country code list (%s); using fallback codes", exc)
    return iso3_to_num, num_to_iso3


def parse_wits_sdmx_json(
    payload: Any,
    hs_version: str = "HS2022",
    num_to_iso3: Optional[Dict[str, str]] = None,
    hs_digits: Optional[int] = 4,
    default_year: int = 2023,
) -> List[Dict[str, Any]]:
    """
    Parse World Bank WITS SDMX v2.1 JSON (TRN or tradestats-tariff) into tariff_policy dicts.
    Averages 6-digit tariff lines up to `hs_digits` (default 4) when specified.
    """
    data_sets = payload.get("dataSets") or []
    structure = payload.get("structure") or {}
    dims = (structure.get("dimensions") or {}).get("series") or []
    obs_dims = (structure.get("dimensions") or {}).get("observation") or []
    if not data_sets or not dims:
        return []

    code_map = num_to_iso3 or M49_FALLBACK_ISO3
    series_map = data_sets[0].get("series") or {}
    dim_values = [d.get("values") or [] for d in dims]
    dim_ids = [str(d.get("id") or "").upper() for d in dims]
    time_values = (obs_dims[0].get("values") or []) if obs_dims else []

    grouped: Dict[Tuple[str, Optional[str], str, int], List[float]] = defaultdict(list)
    prod_descriptions: Dict[str, str] = {}

    for key_str, series_obj in series_map.items():
        indices = [int(i) for i in key_str.split(":")]
        meta: Dict[str, str] = {}
        meta_names: Dict[str, str] = {}
        for pos, dim_id in enumerate(dim_ids):
            if pos < len(indices) and indices[pos] < len(dim_values[pos]):
                v = dim_values[pos][indices[pos]]
                meta[dim_id] = str(v.get("id") or v.get("name") or "").strip()
                meta_names[dim_id] = str(v.get("name") or v.get("id") or "").strip()

        rep_raw = meta.get("REPORTER", "").strip()
        rep = rep_raw.upper() if ISO3_RE.match(rep_raw.upper()) else (
            code_map.get(rep_raw) or code_map.get(rep_raw.zfill(3), "")
        )
        if not ISO3_RE.match(rep):
            continue

        par_raw = meta.get("PARTNER", "").strip()
        par_up = par_raw.upper()
        if par_up in ("", "000", "WLD", "ALL"):
            exporter_iso3: Optional[str] = None
        elif ISO3_RE.match(par_up):
            exporter_iso3 = par_up
        else:
            mapped_par = code_map.get(par_raw) or code_map.get(par_raw.zfill(3), "")
            exporter_iso3 = mapped_par if ISO3_RE.match(mapped_par) else None

        prod_key = "PRODUCTCODE" if "PRODUCTCODE" in meta else "PRODUCT"
        prod_raw = meta.get(prod_key, "").strip()
        prod_name = meta_names.get(prod_key, "").strip()
        if not prod_raw or prod_raw.upper() in ("TOTAL", "ALL"):
            continue
        if prod_raw.isdigit() and hs_digits:
            hs_code = prod_raw[:hs_digits]
        else:
            hs_code = prod_raw[:20]
        if prod_name and hs_code not in prod_descriptions:
            prod_descriptions[hs_code] = prod_name

        observations = series_obj.get("observations") or {}
        for t_idx_str, obs_arr in observations.items():
            if not obs_arr or obs_arr[0] is None:
                continue
            try:
                rate_pct = float(obs_arr[0])
                if rate_pct < 0:
                    continue
                yr_val = str(time_values[int(t_idx_str)].get("id")) if time_values else str(default_year)
                yr = int(yr_val[:4])
            except (ValueError, IndexError, TypeError):
                continue

            grouped[(rep, exporter_iso3, hs_code, yr)].append(rate_pct)

    out: List[Dict[str, Any]] = []
    for (rep, exporter_iso3, hs_code, yr), rates in sorted(
        grouped.items(),
        key=lambda kv: (kv[0][0], kv[0][1] or "", kv[0][2], kv[0][3]),
    ):
        avg_rate = sum(rates) / len(rates)
        out.append({
            "importer_iso3": rep,
            "exporter_iso3": exporter_iso3,
            "hs_code": hs_code,
            "hs_version": hs_version,
            "hs_desc": prod_descriptions.get(hs_code) or f"HS {hs_code}",
            "tariff_type": "AD_VALOREM",
            "tariff_rate_pct": round(avg_rate, 4),
            "effective_from": date(yr, 1, 1),
            "effective_to": None,
            "policy_note": "WITS UNCTAD TRAINS Reported Applied Tariff",
        })
    return out


def insert_tariff_records(
    conn,
    records: Sequence[Dict[str, Any]],
    source_name: str = "World Bank WITS",
    source_url: str = "https://wits.worldbank.org/",
    license_note: str = "World Bank WITS / UNCTAD TRAINS Tariff Database",
    source_version: str = "WITS_TRAINS",
    dry_run: bool = False,
    database_url: str = DATABASE_URL,
) -> Tuple[int, int]:
    if dry_run:
        log.info("[DRY RUN] Parsed %d tariff policy rows", len(records))
        if records:
            log.info("[DRY RUN] Sample tariff row: %s", records[0])
        return len(records), 0

    conn = ensure_alive_conn(conn, database_url)
    cur = conn.cursor()
    sync_sequences(cur)
    source_id = ensure_data_source(cur, source_name, source_url, license_note, source_version)
    batch_id = create_batch(cur, source_id, len(records))
    conn.commit()

    country_cache = load_country_cache(cur)
    product_cache = load_product_cache(cur)
    ensure_products(
        cur,
        product_cache,
        ((r["hs_code"], r["hs_version"], r.get("hs_desc") or f"HS {r['hs_code']}") for r in records),
    )

    to_insert: List[Tuple[Any, ...]] = []
    rejected = 0
    for r in records:
        imp_id = country_cache.get(r["importer_iso3"])
        exp_iso3 = r.get("exporter_iso3")
        exp_id = country_cache.get(exp_iso3) if exp_iso3 else None
        prod_id = product_cache.get((r["hs_code"], r["hs_version"]))
        rate_dec = float(r["tariff_rate_pct"]) / 100.0
        if not imp_id or (exp_iso3 and not exp_id) or not prod_id or rate_dec < 0:
            rejected += 1
            continue

        to_insert.append((
            imp_id,
            exp_id,
            prod_id,
            r.get("tariff_type", "AD_VALOREM"),
            rate_dec,
            r.get("rate_unit", "% ad valorem"),
            r["effective_from"],
            r.get("effective_to"),
            source_id,
            batch_id,
            r.get("policy_note"),
        ))

    if to_insert:
        execute_values(
            cur,
            """
            INSERT INTO tariff_policy
                (importer_country_id, exporter_country_id, product_id,
                 tariff_type, tariff_rate, rate_unit,
                 effective_from, effective_to, source_id, batch_id, policy_note)
            VALUES %s
            """,
            to_insert,
            page_size=1000,
        )
    loaded = len(to_insert)
    complete_batch(cur, batch_id, len(records), loaded, rejected)
    conn.commit()
    cur.close()
    return loaded, rejected


def ingest_wits_tariffs(
    conn,
    years: Sequence[int],
    reporters: Sequence[str],
    hs_codes: Sequence[str],
    hs_version: str = "HS2022",
    hs_digits: int = 4,
    wits_file: Optional[str] = None,
    wits_source: str = "auto",
    delay_sec: float = 0.5,
    dry_run: bool = False,
    database_url: str = DATABASE_URL,
) -> Tuple[int, int]:
    if wits_file:
        records: List[Dict[str, Any]] = []
        wits_path = Path(wits_file)
        if not wits_path.exists():
            log.error("WITS tariff file not found: %s", wits_file)
            return 0, 0
        with open(wits_path, "r", encoding="utf-8-sig", newline="") as fh:
            for row in csv.DictReader(fh):
                imp = str(row.get("importer_iso3") or row.get("Reporter") or row.get("ReporterISO3") or "").strip().upper()
                exp_raw = str(row.get("exporter_iso3") or row.get("Partner") or row.get("PartnerISO3") or "").strip().upper()
                exp = None if exp_raw in ("", "WLD", "ALL", "000") else exp_raw
                hs = str(row.get("hs_code") or row.get("Product") or row.get("ProductCode") or "").strip()
                rate_str = row.get("tariff_rate_pct") or row.get("SimpleAverage") or row.get("Rate") or row.get("TariffRate")
                eff_from_raw = str(row.get("effective_from") or f"{row.get('Year', '2023')}-01-01").strip()
                if not ISO3_RE.match(imp) or not hs or rate_str in (None, ""):
                    continue
                try:
                    eff_from = date.fromisoformat(eff_from_raw[:10])
                    rate_pct = float(rate_str)
                except ValueError:
                    continue
                records.append({
                    "importer_iso3": imp,
                    "exporter_iso3": exp,
                    "hs_code": hs,
                    "hs_version": str(row.get("hs_version") or hs_version).strip(),
                    "tariff_type": str(row.get("tariff_type") or "AD_VALOREM").upper(),
                    "tariff_rate_pct": rate_pct,
                    "effective_from": eff_from,
                    "effective_to": None,
                    "policy_note": row.get("policy_note") or "WITS UNCTAD TRAINS Bulk Import",
                })
        return insert_tariff_records(conn, records, dry_run=dry_run)

    iso3_to_num, num_to_iso3 = _build_wits_country_maps()
    hs6_codes = [c for c in hs_codes if len(c.strip()) == 6 and c.strip().isdigit()]
    prod_param = ";".join(hs6_codes) if hs6_codes else "all"
    target_hs4 = {c.strip()[:4] for c in hs_codes if c.strip()} if hs_digits == 4 and hs_codes else None

    all_records: List[Dict[str, Any]] = []
    for rep in reporters:
        rep_iso3 = rep.upper()
        rep_num = iso3_to_num.get(rep_iso3)
        for yr in years:
            parsed: List[Dict[str, Any]] = []
            if wits_source in ("auto", "trn") and rep_num:
                url = WITS_TRN_API_TEMPLATE.format(
                    reporter=urllib.parse.quote(rep_num),
                    partner="000",
                    product=urllib.parse.quote(prod_param),
                    year=yr,
                )
                log.info("Querying WITS TRAINS tariffs for %s [code=%s] (%s)...", rep_iso3, rep_num, yr)
                try:
                    payload = fetch_json(url, timeout=12)
                    parsed = parse_wits_sdmx_json(
                        payload,
                        hs_version=hs_version,
                        num_to_iso3=num_to_iso3,
                        hs_digits=hs_digits,
                        default_year=yr,
                    )
                except Exception as exc:
                    if wits_source == "trn":
                        log.warning("  -> WITS TRN query skipped for %s (%s): %s", rep_iso3, yr, exc)
                    else:
                        log.warning("  -> WITS TRN failed (%s); trying tradestats-tariff fallback...", exc)

            if not parsed and wits_source in ("auto", "tradestats"):
                ts_url = WITS_TRADESTATS_TARIFF_TEMPLATE.format(
                    reporter=urllib.parse.quote(rep_iso3.lower()),
                    year=yr,
                )
                if wits_source == "tradestats":
                    log.info("Querying WITS tradestats-tariff for %s (%s)...", rep_iso3, yr)
                try:
                    payload = fetch_json(ts_url, timeout=20)
                    parsed = parse_wits_sdmx_json(
                        payload,
                        hs_version=hs_version,
                        num_to_iso3=num_to_iso3,
                        hs_digits=hs_digits,
                        default_year=yr,
                    )
                except Exception as exc:
                    log.warning("  -> WITS fallback skipped for %s (%s): %s", rep_iso3, yr, exc)

            if target_hs4 and parsed:
                filtered = [r for r in parsed if r["hs_code"][:4] in target_hs4]
                if filtered:
                    parsed = filtered

            all_records.extend(parsed)
            log.info("  -> parsed %d tariff rates for %s (%s)", len(parsed), rep_iso3, yr)
            if delay_sec > 0:
                time.sleep(delay_sec)

    return insert_tariff_records(conn, all_records, dry_run=dry_run, database_url=database_url)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(
        description="Ingest real global trade & tariff data into PostgreSQL."
    )
    parser.add_argument("--sync-countries", action="store_true", help="Sync ~217 sovereign economies from World Bank API")
    parser.add_argument("--countries-json", help="Optional local World Bank countries JSON file")
    parser.add_argument("--export-countries-csv", help="Optional path to write updated countries CSV")

    parser.add_argument("--comtrade", action="store_true", help="Fetch bilateral trade from UN Comtrade API v1")
    parser.add_argument("--comtrade-file", help="Optional local UN Comtrade v1 JSON payload file")
    parser.add_argument("--api-key", default=os.getenv("COMTRADE_API_KEY"), help="Optional UN Comtrade subscription key")

    parser.add_argument("--baci-file", help="Path to CEPII BACI CSV or ZIP file")
    parser.add_argument("--baci-countries", help="Path to BACI country_codes_*.csv")
    parser.add_argument("--baci-products", help="Path to BACI product_codes_*.csv")
    parser.add_argument("--hs-digits", type=int, default=4, choices=[4, 6], help="Aggregate BACI HS6 codes to 4 or 6 digits")
    parser.add_argument("--single-flow", action="store_true", help="For BACI, insert EXPORT rows only (default inserts EXPORT+IMPORT)")

    parser.add_argument("--wits-tariffs", action="store_true", help="Fetch MFN tariff rates from World Bank WITS TRAINS API")
    parser.add_argument("--wits-source", default="auto", choices=["auto", "tradestats", "trn"], help="WITS API source mode (default: auto)")
    parser.add_argument("--wits-file", help="Optional local WITS/TRAINS CSV file")

    parser.add_argument("--years", type=int, nargs="+", default=[2023, 2024], help="Target years")
    parser.add_argument("--reporters", nargs="+", help="Reporter ISO3 codes (or 'ALL' for all DB countries)")
    parser.add_argument("--hs-codes", nargs="+", help="HS product codes (defaults to DB product table)")
    parser.add_argument("--hs-version", default="HS2022", help="Product HS version tag (default: HS2022)")
    parser.add_argument("--max-requests", type=int, default=50, help="Max API requests per Comtrade run")
    parser.add_argument("--database-url", default=DATABASE_URL, help="Target PostgreSQL connection URI")
    parser.add_argument("--dry-run", action="store_true", help="Parse and preview without writing to PostgreSQL")

    args = parser.parse_args()
    if not any([args.sync_countries, args.comtrade, args.comtrade_file, args.baci_file, args.wits_tariffs, args.wits_file]):
        parser.print_help()
        return

    conn = None if args.dry_run else get_conn(args.database_url)

    try:
        if args.sync_countries:
            sync_worldbank_countries(
                conn,
                countries_json_path=args.countries_json,
                export_csv_path=args.export_countries_csv,
                dry_run=args.dry_run,
            )

        reporters = args.reporters or ["USA", "CHN", "DEU", "IND", "GBR", "JPN"]
        hs_codes = args.hs_codes or ["8517", "8542", "8471", "8703", "2709", "3004"]

        if conn is not None:
            cur = conn.cursor()
            if args.reporters and len(args.reporters) == 1 and args.reporters[0].upper() == "ALL":
                cur.execute("SELECT iso3 FROM country ORDER BY country_id")
                reporters = [r[0] for r in cur.fetchall()]
            if not args.hs_codes:
                cur.execute("SELECT DISTINCT hs_code FROM product ORDER BY hs_code")
                db_hs = [r[0] for r in cur.fetchall()]
                if db_hs:
                    hs_codes = db_hs
            cur.close()

        if args.comtrade or args.comtrade_file:
            loaded, rejected = ingest_comtrade(
                conn,
                years=args.years,
                reporters=reporters,
                hs_codes=hs_codes,
                hs_version=args.hs_version,
                api_key=args.api_key,
                comtrade_file=args.comtrade_file,
                max_requests=args.max_requests,
                dry_run=args.dry_run,
                database_url=args.database_url,
            )
            log.info("Comtrade finished. Loaded=%d | Rejected=%d", loaded, rejected)

        if args.baci_file:
            loaded, rejected = ingest_baci(
                conn,
                baci_file=args.baci_file,
                baci_countries=args.baci_countries,
                baci_products=args.baci_products,
                hs_digits=args.hs_digits,
                hs_version=args.hs_version,
                years_filter=args.years if "--years" in sys.argv else None,
                both_flows=not args.single_flow,
                dry_run=args.dry_run,
                database_url=args.database_url,
            )
            log.info("BACI finished. Loaded=%d | Rejected=%d", loaded, rejected)

        if args.wits_tariffs or args.wits_file:
            loaded, rejected = ingest_wits_tariffs(
                conn,
                years=args.years,
                reporters=reporters,
                hs_codes=hs_codes,
                hs_version=args.hs_version,
                hs_digits=args.hs_digits,
                wits_file=args.wits_file,
                wits_source=args.wits_source,
                dry_run=args.dry_run,
                database_url=args.database_url,
            )
            log.info("WITS tariffs finished. Loaded=%d | Rejected=%d", loaded, rejected)
    finally:
        if conn is not None:
            conn.close()


if __name__ == "__main__":
    main()
