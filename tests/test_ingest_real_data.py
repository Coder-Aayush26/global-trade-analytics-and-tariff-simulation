"""
Unit tests for etl/ingest_real_data.py and TopoJSON country metadata coverage.
Run with:
    backend\\.venv\\Scripts\\python.exe -m unittest tests/test_ingest_real_data.py -v
"""

from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "etl"))

import ingest_real_data as ird  # noqa: E402


class FakeCursor:
    def __init__(self, countries=None, products=None):
        self.countries = countries or {"USA": 1, "CHN": 2, "IND": 7, "TZA": 199}
        self.products = products or {("8517", "HS2022"): 1}
        self.executed = []
        self._last_fetchone = None
        self._last_fetchall = []
        self.rowcount = 0

    def execute(self, sql, params=None):
        self.executed.append((sql, params))
        s = " ".join(sql.split()).lower()
        if "select source_id from data_source" in s:
            self._last_fetchone = (10,)
        elif "insert into ingestion_batch" in s:
            self._last_fetchone = (99,)
        elif "select iso3, country_id from country" in s:
            self._last_fetchall = list(self.countries.items())
        elif "select hs_code, hs_version, product_id from product" in s:
            self._last_fetchall = [(k[0], k[1], pid) for k, pid in self.products.items()]
        else:
            self._last_fetchone = None
            self._last_fetchall = []

    def fetchone(self):
        return self._last_fetchone

    def fetchall(self):
        return self._last_fetchall

    def close(self):
        pass


class FakeConn:
    def __init__(self, cursor: FakeCursor):
        self._cursor = cursor
        self.commits = 0

    def cursor(self):
        return self._cursor

    def commit(self):
        self.commits += 1

    def close(self):
        pass


class TestRealDataIngestion(unittest.TestCase):
    def test_parse_worldbank_countries_filters_aggregates(self):
        payload = [
            {"page": 1, "pages": 1, "total": 4},
            [
                {
                    "id": "AFE",
                    "iso2Code": "ZH",
                    "name": "Africa Eastern and Southern",
                    "region": {"id": "NA", "value": "Aggregates"},
                    "incomeLevel": {"id": "NA", "value": "Aggregates"},
                },
                {
                    "id": "TZA",
                    "iso2Code": "TZ",
                    "name": "Tanzania",
                    "region": {"id": "SSF", "value": "Sub-Saharan Africa"},
                    "incomeLevel": {"id": "LMC", "value": "Lower middle income"},
                },
                {
                    "id": "USA",
                    "iso2Code": "US",
                    "name": "United States",
                    "region": {"id": "NAC", "value": "North America"},
                    "incomeLevel": {"id": "HIC", "value": "High income"},
                },
                {
                    "id": "INVALID1",
                    "iso2Code": "XX",
                    "name": "Bad Code",
                    "region": {"id": "ECS", "value": "Europe"},
                    "incomeLevel": {"id": "HIC", "value": "High income"},
                },
            ],
        ]
        rows = ird.parse_worldbank_countries(payload)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0], ("TZA", "TZ", "Tanzania", "Sub-Saharan Africa", "Lower middle income"))
        self.assertEqual(rows[1], ("USA", "US", "United States", "North America", "High income"))

    def test_parse_comtrade_records_filters_world_and_sub_breakdowns(self):
        m49 = ird.build_comtrade_m49_map({
            "results": [
                {"id": 842, "iso3": "USA"},
                {"id": 156, "iso3": "CHN"},
                {"id": 834, "iso3": "TZA"},
            ]
        })
        raw = [
            # World partner -> should be ignored
            {
                "period": 2024, "reporterCode": 842, "partnerCode": 0, "partner2Code": 0,
                "motCode": 0, "customsCode": "C00", "flowCode": "X", "cmdCode": "8517", "primaryValue": 999999,
            },
            # Non-total mode of transport -> should be ignored
            {
                "period": 2024, "reporterCode": 842, "partnerCode": 156, "partner2Code": 0,
                "motCode": 1000, "customsCode": "C00", "flowCode": "M", "cmdCode": "8517", "primaryValue": 500,
            },
            # Valid bilateral record
            {
                "period": 2024, "reporterCode": 842, "partnerCode": 834, "partner2Code": 0,
                "motCode": 0, "customsCode": "C00", "flowCode": "X", "cmdCode": "8517",
                "cmdDesc": "Telephone sets", "primaryValue": 12500000.5, "qty": 4200, "qtyUnitAbbr": "items", "netWgt": 810.0,
            },
        ]
        parsed, skipped = ird.parse_comtrade_records(raw, m49, hs_version="HS2022")
        self.assertEqual(skipped, 0)
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0]["reporter_iso3"], "USA")
        self.assertEqual(parsed[0]["partner_iso3"], "TZA")
        self.assertEqual(parsed[0]["flow_direction"], "EXPORT")
        self.assertEqual(parsed[0]["period_year"], 2024)
        self.assertAlmostEqual(parsed[0]["trade_value_usd"], 12500000.5)

    def test_ingest_baci_zip_aggregates_hs6_to_hs4_and_both_flows(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            zip_path = Path(tmpdir) / "BACI_HS22_Y2024_sample.zip"
            with zipfile.ZipFile(zip_path, "w") as zf:
                zf.writestr(
                    "country_codes_V202601.csv",
                    "country_code,country_name,country_iso2,country_iso3\n"
                    "842,USA,US,USA\n"
                    "834,Tanzania,TZ,TZA\n",
                )
                zf.writestr(
                    "product_codes_HS22_V202601.csv",
                    "code,description\n"
                    "851712,Smartphones\n"
                    "851762,Networking routers\n",
                )
                # Two HS6 lines inside HS 8517 between USA (842) and Tanzania (834)
                zf.writestr(
                    "BACI_HS22_Y2024_V202601.csv",
                    "t,i,j,k,v,q\n"
                    "2024,842,834,851712,150.5,2.0\n"
                    "2024,842,834,851762,49.5,1.0\n",
                )

            cur = FakeCursor()
            conn = FakeConn(cur)
            # Capture execute_values calls by monkeypatching module attribute briefly
            inserted_batches = []
            orig_ev = ird.execute_values

            def fake_ev(c, sql, argslist, page_size=1000):
                inserted_batches.append((sql, list(argslist)))
                c.rowcount = len(argslist)

            ird.execute_values = fake_ev
            try:
                loaded, rejected = ird.ingest_baci(
                    conn,
                    baci_file=str(zip_path),
                    hs_digits=4,
                    hs_version="HS2022",
                    both_flows=True,
                )
            finally:
                ird.execute_values = orig_ev

            self.assertEqual(rejected, 0)
            self.assertEqual(loaded, 2)  # EXPORT (USA->TZA) + IMPORT (TZA->USA)
            rows = inserted_batches[-1][1]
            self.assertEqual(len(rows), 2)
            export_row = [r for r in rows if r[4] == "EXPORT"][0]
            import_row = [r for r in rows if r[4] == "IMPORT"][0]
            # (150.5 + 49.5) * 1000 = 200,000 USD
            self.assertAlmostEqual(export_row[5], 200000.0)
            self.assertAlmostEqual(import_row[5], 200000.0)
            # (2.0 + 1.0) = 3.0 tonnes -> 3000 kg
            self.assertAlmostEqual(export_row[6], 3.0)
            self.assertAlmostEqual(export_row[8], 3000.0)

    def test_parse_wits_countries_xml_and_sdmx_numeric_hs4_aggregation(self):
        xml = """<?xml version="1.0" encoding="utf-8"?>
        <wits:Countries xmlns:wits="http://wits.worldbank.org">
          <wits:Country>
            <wits:countryCode>840</wits:countryCode>
            <wits:iso3Code>USA</wits:iso3Code>
            <wits:countryName>United States</wits:countryName>
            <wits:isGroup>N</wits:isGroup>
          </wits:Country>
          <wits:Country>
            <wits:countryCode>WLD</wits:countryCode>
            <wits:iso3Code>WLD</wits:iso3Code>
            <wits:countryName>World</wits:countryName>
            <wits:isGroup>Y</wits:isGroup>
          </wits:Country>
        </wits:Countries>"""
        iso3_to_num, num_to_iso3 = ird.parse_wits_countries_xml(xml)
        self.assertEqual(iso3_to_num["USA"], "840")
        self.assertNotIn("WLD", iso3_to_num)

        payload = {
            "dataSets": [
                {
                    "series": {
                        "0:0:0": {"observations": {"0": [10.0]}},
                        "0:0:1": {"observations": {"0": [20.0]}},
                        "0:1:0": {"observations": {"0": [5.0]}},
                    }
                }
            ],
            "structure": {
                "dimensions": {
                    "series": [
                        {"id": "REPORTER", "values": [{"id": "840"}]},
                        {"id": "PARTNER", "values": [{"id": "000"}, {"id": "410"}]},
                        {"id": "PRODUCTCODE", "values": [{"id": "851712"}, {"id": "851762"}]},
                    ],
                    "observation": [
                        {"id": "TIME_PERIOD", "values": [{"id": "2022"}]}
                    ],
                }
            },
        }
        rows = ird.parse_wits_sdmx_json(payload, hs_version="HS2022", num_to_iso3=num_to_iso3, hs_digits=4)
        self.assertEqual(len(rows), 2)
        mfn = [r for r in rows if r["exporter_iso3"] is None][0]
        pref = [r for r in rows if r["exporter_iso3"] == "KOR"][0]
        self.assertEqual(mfn["importer_iso3"], "USA")
        self.assertEqual(mfn["hs_code"], "8517")
        self.assertAlmostEqual(mfn["tariff_rate_pct"], 15.0)
        self.assertAlmostEqual(pref["tariff_rate_pct"], 5.0)

    def test_resolve_missing_baci_file_returns_none_gracefully(self):
        self.assertIsNone(ird.resolve_baci_file(r"path\to\BACI_HS22_Y2024_V202601.zip"))

    def test_worldmap_covers_all_numbered_topojson_geometries(self):
        topo = json.loads((ROOT / "frontend" / "public" / "countries-110m.json").read_text(encoding="utf-8"))
        ts = (ROOT / "frontend" / "src" / "components" / "worldMapData.ts").read_text(encoding="utf-8")
        mapped_nums = set(re.findall(r"'(\d{3})':\s*\['[A-Z]{3}'", ts))
        missing = []
        for g in topo["objects"]["countries"]["geometries"]:
            gid = str(g.get("id") or "").strip()
            if gid and gid.zfill(3) not in mapped_nums:
                missing.append((gid, g["properties"]["name"]))
        self.assertEqual(missing, [], f"Unmapped numeric TopoJSON IDs: {missing}")


if __name__ == "__main__":
    unittest.main()
