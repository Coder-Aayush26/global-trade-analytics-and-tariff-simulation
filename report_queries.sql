-- =============================================================================
-- Demo Video & Report Queries (Ready to Copy-Paste in psql)
-- Global Trade Analytics & Dynamic Tariff Policy Simulation
-- =============================================================================
-- Connect command (Linux/Ubuntu):
--   psql -h localhost -U postgres -d trade_db
--
-- Pre-recording psql display setup (run once before recording):
--   \pset border 2
--   \x auto
--   \! clear
-- =============================================================================


-- =============================================================================
-- PART 2 DEMO (Aditya Kumar) — Tables, Constraints & Live Integrity Rejection
-- =============================================================================

-- 2A. List all 13 relational tables
\dt

-- 2B. Row counts across core tables
SELECT 'country' AS tbl, COUNT(*) FROM country
UNION ALL SELECT 'product', COUNT(*) FROM product
UNION ALL SELECT 'trade_observation', COUNT(*) FROM trade_observation
UNION ALL SELECT 'tariff_policy', COUNT(*) FROM tariff_policy
UNION ALL SELECT 'trade_agreement', COUNT(*) FROM trade_agreement
UNION ALL SELECT 'agreement_member', COUNT(*) FROM agreement_member;

-- 2C. Inspect table structure, PK, FKs, Indexes, and CHECK constraints
\d trade_observation

-- 2D. Sample records from reference and fact tables
SELECT country_id, iso3, country_name, region, income_group
FROM country
ORDER BY country_id
LIMIT 5;

SELECT trade_id, reporter_country_id, partner_country_id, product_id,
       period_year, flow_direction, trade_value_usd
FROM trade_observation
LIMIT 5;

-- 2E. Live declarative integrity test (EXPECTED TO FAIL with check_violation)
-- Proves PostgreSQL rejects negative trade values at the database layer.
INSERT INTO trade_observation
    (reporter_country_id, partner_country_id, product_id,
     period_year, flow_direction, trade_value_usd, source_id)
VALUES (1, 2, 1, 2022, 'IMPORT', -100.00, 1);


-- =============================================================================
-- PART 3 DEMO (Aayush) — Analytical Queries, Trigger, Function & Simulation
-- Clear screen before starting Part 3:  \! clear
-- =============================================================================

-- ---------------------------------------------------------------------------
-- Query 2 (Demo): Multi-table INNER JOIN (Self-Role Join) + GROUP BY + SUM()
-- Joins trade_observation with country twice (r = reporter, p = partner).
-- ---------------------------------------------------------------------------
SELECT r.country_name AS reporter, p.country_name AS partner,
       SUM(t.trade_value_usd) AS total_export_usd
FROM trade_observation t
JOIN country r ON r.country_id = t.reporter_country_id
JOIN country p ON p.country_id = t.partner_country_id
WHERE r.iso3 = 'IND' AND t.flow_direction = 'EXPORT'
GROUP BY r.country_name, p.country_name
ORDER BY total_export_usd DESC
LIMIT 5;

-- ---------------------------------------------------------------------------
-- Query 4 (Demo): Nested Subquery + HAVING vs WHERE (2023 Above-Avg Importers)
-- Inner derived table computes per-country totals; HAVING filters grouped rows.
-- ---------------------------------------------------------------------------
SELECT c.country_name, SUM(t.trade_value_usd) AS imports_2023_usd
FROM trade_observation t
JOIN country c ON c.country_id = t.reporter_country_id
WHERE t.flow_direction = 'IMPORT' AND t.period_year = 2023
GROUP BY c.country_name
HAVING SUM(t.trade_value_usd) > (
    SELECT AVG(country_total)
    FROM (
        SELECT SUM(trade_value_usd) AS country_total
        FROM trade_observation
        WHERE flow_direction = 'IMPORT' AND period_year = 2023
        GROUP BY reporter_country_id
    ) x
)
ORDER BY imports_2023_usd DESC
LIMIT 6;

-- ---------------------------------------------------------------------------
-- Query 5 (Demo): View + Window Function RANK() OVER (...)
-- Uses vw_top_trade_partners to rank India's top 3 export partners in 2023.
-- ---------------------------------------------------------------------------
SELECT reporter_country, partner_country, period_year, total_value_usd, partner_rank
FROM vw_top_trade_partners
WHERE reporter_country = 'India'
  AND flow_direction = 'EXPORT'
  AND period_year = 2023
  AND partner_rank <= 3
ORDER BY partner_rank;

-- ---------------------------------------------------------------------------
-- Query 6 (Demo): UPDATE + AFTER UPDATE Trigger (tariff_audit)
-- Raises US tariff on Chinese smartphones from 15% (0.15) to 30% (0.30).
-- ---------------------------------------------------------------------------
-- Step 6a: View current active rate (should show 0.150000)
SELECT tariff_policy_id, tariff_rate, effective_from, effective_to
FROM tariff_policy
WHERE importer_country_id = 1
  AND exporter_country_id = 2
  AND product_id = 1
  AND effective_to IS NULL;

-- Step 6b: Update tariff rate (fires trig_tariff_policy_audit automatically)
UPDATE tariff_policy
SET tariff_rate = 0.30
WHERE importer_country_id = 1
  AND exporter_country_id = 2
  AND product_id = 1
  AND effective_to IS NULL;

-- Step 6c: Verify automatic audit row in tariff_audit
SELECT audit_id, tariff_policy_id, operation, old_tariff_rate, new_tariff_rate, changed_by
FROM tariff_audit
WHERE operation = 'U'
ORDER BY audit_id DESC
LIMIT 1;

-- ---------------------------------------------------------------------------
-- Query 8 (Demo): Temporal Stored Function — get_effective_tariff_rate()
-- Checks half-open interval [effective_from, effective_to) and precedence
-- (partner-specific 'PREFERENTIAL' override beats general 'MFN').
-- ---------------------------------------------------------------------------
SELECT * FROM get_effective_tariff_rate(1, 2, 1, DATE '2023-06-01');

-- ---------------------------------------------------------------------------
-- Query 9 (Demo): Atomic PL/pgSQL Simulation — run_tariff_scenario()
-- Scenario 1 (India raises tariff on Chinese smartphones 20% -> 30%, eps=-0.5).
-- ---------------------------------------------------------------------------
-- Step 9a: Execute simulation atomically
SELECT run_tariff_scenario(1, -0.5, '1.0') AS run_id;

-- Step 9b: Inspect simulated import & revenue impact via 5-table join view
SELECT importer_country, exporter_country, hs_code,
       baseline_import_value, proposed_tariff_rate,
       estimated_import_value_after, estimated_revenue_after
FROM vw_scenario_comparison
WHERE run_id = (SELECT MAX(run_id) FROM simulation_run);


-- =============================================================================
-- ADDITIONAL REPORT QUERIES (Q1, Q3, Q7 — Included for Completeness)
-- =============================================================================

-- Query 1: Basic SELECT with WHERE — Indian smartphone exports > $1B (2023)
SELECT trade_id, period_year, flow_direction, partner_country_id, trade_value_usd
FROM trade_observation
WHERE reporter_country_id = 7
  AND product_id = 1
  AND flow_direction = 'EXPORT'
  AND period_year = 2023
  AND trade_value_usd > 1000000000
ORDER BY trade_value_usd DESC;

-- Query 3: Aggregate Functions — Annual USA Trade Summary
SELECT t.period_year,
       COUNT(*) AS records,
       SUM(CASE WHEN t.flow_direction = 'EXPORT' THEN t.trade_value_usd END) AS exports_usd,
       SUM(CASE WHEN t.flow_direction = 'IMPORT' THEN t.trade_value_usd END) AS imports_usd,
       ROUND(AVG(t.trade_value_usd), 2) AS avg_record_usd
FROM trade_observation t
JOIN country c ON c.country_id = t.reporter_country_id
WHERE c.iso3 = 'USA'
GROUP BY t.period_year
ORDER BY t.period_year;

-- Query 7: INSERT then DELETE with Audit Logging
-- INSERT INTO tariff_policy (importer_country_id, exporter_country_id, product_id,
--     tariff_type, tariff_rate, effective_from, source_id)
-- VALUES (1, 2, 20, 'AD_VALOREM', 0.05, '2024-01-01', 1);
--
-- DELETE FROM tariff_policy
-- WHERE importer_country_id = 1 AND exporter_country_id = 2
--   AND product_id = 20 AND effective_from = '2024-01-01';
--
-- SELECT audit_id, tariff_policy_id, operation, old_tariff_rate, new_tariff_rate
-- FROM tariff_audit WHERE operation = 'D' ORDER BY audit_id DESC LIMIT 1;


-- =============================================================================
-- PRE-RECORDING RESET (Run ONLY if you rehearsed Query 6 before recording)
-- =============================================================================
-- UPDATE tariff_policy SET tariff_rate = 0.15 WHERE tariff_policy_id = 403;
