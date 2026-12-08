"""
ETL: Validate and load trade/tariff data from CSV files into PostgreSQL.

Usage:
    python load_postgres.py --file data/trade_data.csv --type trade
    python load_postgres.py --file data/tariff_data.csv --type tariff

Expected CSV columns for trade:
    reporter_iso3, partner_iso3, hs_code, hs_version, period_year,
    flow_direction, trade_value_usd, [quantity, quantity_unit, net_weight_kg]

Expected CSV columns for tariff:
    importer_iso3, exporter_iso3 (blank=MFN), hs_code, hs_version,
    tariff_type, tariff_rate_pct, effective_from, [effective_to]
"""

import argparse
import logging
import os
import re
from pathlib import Path
from typing import Optional

import pandas as pd
import psycopg2
from dotenv import load_dotenv
from psycopg2.extras import execute_values

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger(__name__)

DATABASE_URL = (
    os.getenv("DATABASE_URL_UNPOOLED")
    or os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/trade_db")
)
SOURCE_ID    = int(os.getenv("ETL_SOURCE_ID", "1"))   # default: UN Comtrade


def get_conn(database_url: str = DATABASE_URL):
    dsn = database_url.strip()
    if dsn.startswith("postgres://"):
        dsn = "postgresql://" + dsn[len("postgres://"):]
    return psycopg2.connect(dsn)


def _sync_sequences(cur) -> None:
    for table, pk in (
        ("ingestion_batch", "batch_id"),
        ("trade_observation", "trade_id"),
        ("tariff_policy", "tariff_policy_id"),
    ):
        cur.execute(
            f"SELECT setval(pg_get_serial_sequence('{table}', '{pk}'), "
            f"GREATEST(COALESCE((SELECT MAX({pk}) FROM {table}), 1), 1))"
        )


def _load_caches(cur) -> tuple[dict[str, int], dict[tuple[str, str], int]]:
    cur.execute("SELECT iso3, country_id FROM country")
    countries = {iso3.upper(): int(cid) for iso3, cid in cur.fetchall()}
    cur.execute("SELECT hs_code, hs_version, product_id FROM product")
    products = {(code.strip(), ver.strip()): int(pid) for code, ver, pid in cur.fetchall()}
    return countries, products


def create_batch(cur, source_id: int, input_count: int) -> int:
    cur.execute("""
        INSERT INTO ingestion_batch (source_id, batch_status, input_record_count)
        VALUES (%s, 'RUNNING', %s)
        RETURNING batch_id
    """, (source_id, input_count))
    return cur.fetchone()[0]


def complete_batch(cur, batch_id: int, loaded: int, rejected: int, status="COMPLETED"):
    cur.execute("""
        UPDATE ingestion_batch
        SET completed_at = NOW(), batch_status = %s,
            loaded_record_count = %s, rejected_record_count = %s
        WHERE batch_id = %s
    """, (status, loaded, rejected, batch_id))


def load_trade(df: pd.DataFrame, conn) -> tuple[int, int]:
    loaded = rejected = 0
    cur = conn.cursor()
    _sync_sequences(cur)
    batch_id = create_batch(cur, SOURCE_ID, len(df))
    conn.commit()

    country_cache, product_cache = _load_caches(cur)
    batch_rows = []

    for idx, row in df.iterrows():
        try:
            rep_iso3 = str(row["reporter_iso3"]).strip().upper()
            par_iso3 = str(row["partner_iso3"]).strip().upper()
            hs_code = str(row["hs_code"]).strip()
            hs_ver = str(row["hs_version"]).strip()

            reporter_id = country_cache.get(rep_iso3)
            partner_id  = country_cache.get(par_iso3)
            product_id  = product_cache.get((hs_code, hs_ver))

            if not reporter_id:
                raise ValueError(f"Unknown reporter ISO3: {row['reporter_iso3']}")
            if not partner_id:
                raise ValueError(f"Unknown partner ISO3: {row['partner_iso3']}")
            if reporter_id == partner_id:
                raise ValueError(f"Reporter equals partner: {rep_iso3}")
            if not product_id:
                raise ValueError(f"Unknown product: {row['hs_code']} / {row['hs_version']}")

            value = float(row["trade_value_usd"])
            if value < 0:
                raise ValueError("Negative trade value")

            flow = str(row["flow_direction"]).strip().upper()
            if flow not in ("IMPORT", "EXPORT"):
                raise ValueError(f"Invalid flow: {flow}")

            qty_raw = row.get("quantity")
            wgt_raw = row.get("net_weight_kg")
            batch_rows.append((
                reporter_id, partner_id, product_id,
                int(row["period_year"]), flow, value,
                float(qty_raw) if pd.notna(qty_raw) and str(qty_raw).strip() else None,
                str(row.get("quantity_unit")).strip() if pd.notna(row.get("quantity_unit")) and str(row.get("quantity_unit")).strip() else None,
                float(wgt_raw) if pd.notna(wgt_raw) and str(wgt_raw).strip() else None,
                SOURCE_ID, batch_id,
            ))
        except Exception as e:
            log.warning("REJECTED row %s: %s", idx, e)
            rejected += 1

    for start in range(0, len(batch_rows), 2000):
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
            batch_rows[start : start + 2000],
            page_size=1000,
        )
        loaded += max(0, cur.rowcount)

    complete_batch(cur, batch_id, loaded, rejected)
    conn.commit()
    cur.close()
    return loaded, rejected


def load_tariff(df: pd.DataFrame, conn) -> tuple[int, int]:
    loaded = rejected = 0
    cur = conn.cursor()
    _sync_sequences(cur)
    batch_id = create_batch(cur, SOURCE_ID, len(df))
    conn.commit()

    country_cache, product_cache = _load_caches(cur)
    batch_rows = []

    for idx, row in df.iterrows():
        try:
            importer_id = country_cache.get(str(row["importer_iso3"]).strip().upper())
            if not importer_id:
                raise ValueError(f"Unknown importer: {row['importer_iso3']}")

            exporter_id: Optional[int] = None
            if pd.notna(row.get("exporter_iso3")) and str(row["exporter_iso3"]).strip():
                exporter_id = country_cache.get(str(row["exporter_iso3"]).strip().upper())
                if not exporter_id:
                    raise ValueError(f"Unknown exporter: {row['exporter_iso3']}")

            product_id = product_cache.get((str(row["hs_code"]).strip(), str(row["hs_version"]).strip()))
            if not product_id:
                raise ValueError(f"Unknown product: {row['hs_code']} / {row['hs_version']}")

            rate_pct = float(row["tariff_rate_pct"])
            rate_dec = rate_pct / 100.0
            if rate_dec < 0:
                raise ValueError("Negative tariff rate")

            effective_from = pd.to_datetime(row["effective_from"]).date()
            effective_to   = (
                pd.to_datetime(row["effective_to"]).date()
                if pd.notna(row.get("effective_to")) and str(row.get("effective_to")).strip()
                else None
            )
            policy_note = (
                str(row.get("policy_note")).strip()
                if pd.notna(row.get("policy_note")) and str(row.get("policy_note")).strip()
                else None
            )

            batch_rows.append((
                importer_id, exporter_id, product_id,
                str(row.get("tariff_type") or "AD_VALOREM").strip().upper(),
                rate_dec,
                str(row.get("rate_unit") or "% ad valorem").strip(),
                effective_from, effective_to,
                SOURCE_ID, batch_id, policy_note,
            ))
        except Exception as e:
            log.warning("REJECTED tariff row %s: %s", idx, e)
            rejected += 1

    for start in range(0, len(batch_rows), 2000):
        execute_values(
            cur,
            """
            INSERT INTO tariff_policy
                (importer_country_id, exporter_country_id, product_id,
                 tariff_type, tariff_rate, rate_unit,
                 effective_from, effective_to, source_id, batch_id, policy_note)
            VALUES %s
            """,
            batch_rows[start : start + 2000],
            page_size=1000,
        )
        loaded += max(0, cur.rowcount)

    complete_batch(cur, batch_id, loaded, rejected)
    conn.commit()
    cur.close()
    return loaded, rejected


def main():
    parser = argparse.ArgumentParser(description="Load trade or tariff CSV into PostgreSQL.")
    parser.add_argument("--file", required=True, help="Path to CSV file")
    parser.add_argument("--type", required=True, choices=["trade", "tariff"])
    args = parser.parse_args()

    df = pd.read_csv(args.file, dtype=str)
    log.info("Loaded %d rows from %s", len(df), args.file)

    conn = get_conn()
    try:
        if args.type == "trade":
            loaded, rejected = load_trade(df, conn)
        else:
            loaded, rejected = load_tariff(df, conn)

        log.info("Done. Loaded: %d | Rejected: %d", loaded, rejected)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
