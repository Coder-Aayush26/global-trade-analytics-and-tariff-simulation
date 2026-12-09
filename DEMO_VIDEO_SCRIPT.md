# DBMS Project Demo Video Script (8:50 Target)

**Project:** Relational Database System for Global Trade Analytics and Dynamic Tariff Policy Simulation  
**Course:** Database Management Systems (DBMS) — Gati Shakti Vishwavidyalaya  
**Team:**  
- **Member 1:** Aayush *(Roll No.: [ROLL NO. 1])*  
- **Member 2:** Aditya Kumar *(Roll No.: 24AI007)*  
**Live App:** https://global-trade-analytics-and-tariff-s.vercel.app/  
**Repository:** https://github.com/Coder-Aayush26/global-trade-analytics-and-tariff-simulation  
**Speaking Pace:** ~125–130 words per minute (~1,120 spoken words total)

---

## Speaker Split Overview

| Segment | Time | Duration | Speaker | Focus |
|---|---|---|---|---|
| **Part 1** | `0:00 – 2:10` | 2 min 10 sec | **Member 1 (Aayush)** | Intro, Problem, Objectives, Architecture & ER Diagram (`Figure 1`) |
| **Part 2** | `2:10 – 4:25` | 2 min 15 sec | **Member 2 (Aditya Kumar)** | 1NF/2NF/3NF/BCNF Normalization, DDL Constraints, Indexes & Live `psql` Constraint Rejection |
| **Part 3** | `4:25 – 6:40` | 2 min 15 sec | **Member 1 (Aayush)** | `psql` SQL Queries (Joins, Subquery + `HAVING`, View + `RANK()`), Trigger, Temporal Function & ACID Simulation |
| **Part 4** | `6:40 – 8:50` | 2 min 10 sec | **Member 2 (Aditya Kumar)** | Live Web App Tour (Every Page Mapped to Underlying SQL/DBMS Concepts) & Conclusion |

---

## Pre-Recording Setup Checklist

1. **Terminal (`psql`):** Connect to `trade_db` with a dark theme and **16 pt+ monospace font**. Keep `database/schema.sql` and `tests/sql_integrity_tests.sql` open in a split editor tab, and keep `report_queries.sql` ready to paste (never type SQL live).
2. **Slides & Report:** Prepare 4 clean slides:
   - Slide 1: Title Slide (Project Title, Aayush & Aditya Kumar `24AI007`, DBMS, GSV)
   - Slide 2: Problem Statement & Scope
   - Slide 3: System Architecture (React → FastAPI/SQLAlchemy → PostgreSQL 16 + DuckDB + ETL)
   - Slide 4: Normalization Summary Table (`1NF`, `2NF`, `3NF/BCNF`, `3 Deliberate Departures`)
   - Keep **Figure 1 (ER Diagram)** from Page 3 of `DBMS_Project_Report.pdf` open full-screen in another window.
3. **Browser:** Pre-open `https://global-trade-analytics-and-tariff-s.vercel.app/` before recording so Render's backend is already warm and pages load instantaneously. Open tabs or bookmark routes: `/` (Command Globe), `/dashboard`, `/map`, `/trade`, `/tariffs`, `/simulator`, `/compare`, `/admin`.
4. **Screen Capture:** Record at **1080p**, clear terminal (`\! clear`) between SQL demos, and export as `demo_video.mp4`.

---

## PART 1 — Member 1: Aayush (`0:00 – 2:10` | 2 min 10 sec)

### `0:00 – 0:25` | Title & Live Hook
- **On Screen / Action:**  
  Start on **Slide 1 (Title Slide)** showing project name, **Aayush** and **Aditya Kumar (24AI007)**, course **DBMS**, Gati Shakti Vishwavidyalaya. At `0:15`, briefly switch to the browser on `/` (**Command Globe** — `https://global-trade-analytics-and-tariff-s.vercel.app/`) and drag the 3D Three.js globe slightly to show live bilateral trade lanes (lime) and tariff walls (coral), pointing at the `30 Economies · 13 Relational tables · ε Elasticity-driven shocks` counters.
- **Narration (Aayush):**  
  > Hello everyone. We are presenting our Database Management Systems project: **A Relational Database System for Global Trade Analytics and Dynamic Tariff Policy Simulation**. I am **Aayush**, and my teammate is **Aditya Kumar**. Over the next nine minutes, we will explain the conceptual database design, normalization, SQL implementation, and how every screen in our live web application maps directly to relational database operations.

---

### `0:25 – 1:05` | Problem Statement, Objectives & Scope
- **On Screen / Action:**  
  Switch to **Slide 2 (Problem & Scope)** with bullets: (1) Bilateral & temporal tariff complexity, (2) Spreadsheets cause redundancy & anomalies, (3) Scope: `30 economies · 20 HS products · 2018–2023 · 10 trade agreements · 4 scenarios`.
- **Narration (Aayush):**  
  > Let us start with the problem. In international trade, a single product—such as smartphones under Harmonized System code `8517`—can have different tariff rates depending on the importing country, the exporting partner, and the effective date. Preferential rates under agreements like USMCA or RCEP override the general Most-Favoured-Nation rate. Storing this in spreadsheets causes data redundancy, update anomalies, no declarative integrity, and no safe way to test policy changes.
  >
  > Our system models **30 economies**, **20 HS commodities**, **six years of trade data (2018–2023)**, **10 trade agreements**, and **four what-if tariff scenarios**—all enforced at the database layer.

---

### `1:05 – 2:10` | Architecture & ER Diagram Walkthrough
- **On Screen / Action:**  
  - `1:05 – 1:25`: Show **Slide 3 (Architecture Diagram)**: Browser (`React 18`) → `FastAPI + SQLAlchemy` → `PostgreSQL 16` (OLTP) alongside embedded `DuckDB` (OLAP) and `Python ETL`.  
  - `1:25 – 2:10`: Switch full-screen to **Figure 1 (ER Diagram from Report Page 3)**. Move the cursor deliberately over each entity and relationship line as you name it:
    1. Blue reference entities: `country`, `product`, `data_source`, `trade_agreement`
    2. Yellow fact tables: `trade_observation` & `tariff_policy`
    3. Point at `reporter / partner 1:N` and `importer / exporter 1:N` lines from `country`
    4. Green junction table: `agreement_member`
    5. Orange simulation sandbox: `tariff_scenario` → `scenario_tariff` / `simulation_run` → `simulation_result`
    6. Grey `tariff_audit`
- **Narration (Aayush):**  
  > Architecturally, **PostgreSQL 16** acts as our ACID transactional core, **DuckDB** runs embedded in-memory columnar analytics for market concentration, **FastAPI with SQLAlchemy** exposes the REST API, and **React** renders the interactive dashboard.
  >
  > Looking at our **Entity-Relationship diagram**, we have **13 entities**. The blue **strong entities**—`country`, `product`, `data_source`, and `trade_agreement`—act as normalized reference dimensions. They feed two core yellow **fact tables**: `trade_observation` and `tariff_policy`.
  >
  > Notice two key ER concepts here. First, `country` has **role-playing relationships**: it participates twice in `trade_observation` as `reporter` and `partner` with **mandatory (`1:N`) participation**, and twice in `tariff_policy` as `importer` (mandatory) and `exporter` (**optional/partial participation**, where `NULL` represents a general MFN rate). Second, the **many-to-many (`M:N`)** relationship between `country` and `trade_agreement` is resolved by the green **associative entity** `agreement_member` using a **composite primary key**.
  >
  > Finally, the four orange tables form an isolated **what-if simulation sandbox**, so official tariffs are never mutated, and the grey `tariff_audit` table captures every policy modification via a database trigger. I will now hand over to **Aditya** to explain normalization and our PostgreSQL implementation.

---

## PART 2 — Member 2: Aditya Kumar (`2:10 – 4:25` | 2 min 15 sec)

### `2:10 – 3:15` | Normalization (`1NF → 2NF → 3NF → BCNF` + Justified Exceptions)
- **On Screen / Action:**  
  Switch to **Slide 4 (Normalization Table)** showing concrete examples for `1NF`, `2NF`, `3NF`, `BCNF`, and the `3 Deliberate Departures`. Point with cursor to each functional dependency (`X → Y`) as you speak.
- **Narration (Aditya):**  
  > Thank you, Aayush. I am **Aditya Kumar**, and I will walk through how our schema satisfies **Third Normal Form (3NF)** and **BCNF**, followed by our PostgreSQL implementation.
  >
  > First, **First Normal Form (1NF)** requires atomic attribute values and a primary key in every relation. We avoid repeating groups by storing a country's trade pact memberships as atomic rows in `agreement_member` rather than a comma-separated list inside `country`. Every table uses either a **surrogate primary key** (`SERIAL`) alongside **natural candidate keys**—such as `iso3` (`UNIQUE`) in `country` and `(hs_code, hs_version)` in `product`.
  >
  > Second, **Second Normal Form (2NF)** eliminates **partial functional dependencies**—where a non-key attribute depends on only *part* of a composite primary key. In `scenario_tariff`, the composite primary key is `(scenario_id, importer_country_id, exporter_country_id, product_id)`, and the non-key attribute `proposed_tariff_rate` depends on all four key attributes together. `agreement_member` is an all-key relation, and all remaining tables have single-attribute primary keys, so partial dependencies cannot exist.
  >
  > Third, **Third Normal Form (3NF)** eliminates **transitive dependencies** ($A \to B \to C$). For example, `trade_id` determines `reporter_country_id`, which determines `region` and `income_group`. If `region` were stored inside `trade_observation`, it would cause update, insertion, and deletion anomalies. Instead, `region` lives solely in `country`, and `license_or_usage_note` lives solely in `data_source`. In nearly every table, every determinant is a candidate key, placing them in **BCNF**.
  >
  > We also made **three deliberate, controlled departures**:
  > 1. `product.hs_chapter` is functionally derivable from `hs_code` and is retained for fast 2-digit chapter roll-ups.
  > 2. `simulation_result` stores derived revenue and percentage-change columns so each historical simulation remains an **immutable snapshot**.
  > 3. `tariff_audit` intentionally omits a foreign key to `tariff_policy` so audit history survives `DELETE` operations.

---

### `3:15 – 4:25` | PostgreSQL Tables, DDL Constraints & Live Integrity Rejection (`psql`)
- **On Screen / Action:**  
  - `3:15 – 3:40`: Flash **Report Section 3.2 (Pages 3–4)** for 3 seconds (overview of all 13 tables & keys), then switch to **Terminal (`psql` on `trade_db`)** and paste blocks `2A`–`2D` from `report_queries.sql`: `\dt` (lists 13 tables), row counts (`30` countries, `20` products, `2052` trade observations, `608` tariff policies), `\d trade_observation` (shows columns, PK, FKs, B-tree indexes, `CHECK` constraints), and sample `SELECT ... LIMIT 5` rows from `country` & `trade_observation`.  
  - `3:40 – 4:05`: Switch to **VS Code (`database/schema.sql` lines `100–140`)**, highlighting `CREATE TABLE trade_observation`: point cursor at `REFERENCES country`, `CHECK (flow_direction IN ('IMPORT','EXPORT'))`, `CHECK (trade_value_usd >= 0)`, `CONSTRAINT chk_reporter_ne_partner CHECK (reporter_country_id <> partner_country_id)`, `CONSTRAINT uq_trade_observation UNIQUE (...)`, and `CREATE INDEX idx_trade_reporter_year_flow`.  
  - `4:05 – 4:25`: Back to `psql`. Paste block `2E` from `report_queries.sql` (negative `trade_value_usd = -100.00`), showing PostgreSQL's `ERROR: new row for relation "trade_observation" violates check constraint`!
- **Narration (Aditya):**  
  > Now let us inspect our physical implementation in **PostgreSQL**. Here in Section 3.2 of the report are all **13 normalized tables**, and switching to `psql`, `\dt` confirms those 13 relations inside `trade_db`—populated with **30 countries**, **20 products**, **2,052 trade observations**, and **608 tariff policies**. Running `\d trade_observation` displays its columns, primary key, foreign keys, B-tree indexes, and `CHECK` rules, and a quick `SELECT LIMIT 5` shows live stored records.
  >
  > Looking at `CREATE TABLE trade_observation` in `schema.sql`, data quality is enforced through **declarative integrity**: **foreign keys** referencing `country`, `product`, `data_source`, and `ingestion_batch`; **domain `CHECK` constraints** enforcing `trade_value_usd >= 0` and `flow_direction IN ('IMPORT', 'EXPORT')`; an **intra-tuple check** preventing circular trade (`reporter_country_id <> partner_country_id`); and a **composite `UNIQUE` business key** preventing duplicate observations.
  >
  > To prove this runs at the engine level, if I attempt to insert a negative trade value of `-100`, PostgreSQL immediately aborts the statement with a **`check_violation` error**, guaranteeing invalid tuples never enter the database. Back to **Aayush** for our core SQL queries, triggers, and stored procedures.

---

## PART 3 — Member 1: Aayush (`4:25 – 6:40` | 2 min 15 sec)

### `4:25 – 5:35` | Core Analytical SQL Queries in `psql` (Q2, Q4, Q5 from `report_queries.sql`)
- **On Screen / Action:**  
  In **Terminal (`psql`)**, clear screen and paste/run **Query 2**, **Query 4**, and **Query 5** one by one from `report_queries.sql`, pausing 2 seconds on each result table and pointing with cursor to the SQL keywords (`JOIN`, `GROUP BY`, `HAVING`, `vw_top_trade_partners`, `RANK() OVER`).
- **Narration (Aayush):**  
  > Thank you, Aditya. Let us examine three key analytical queries from `report_queries.sql` and the relational operations behind them.
  >
  > **Query 2** ranks India's top export partners across all years. Notice *where* the join happens: `trade_observation t` performs two **`INNER JOIN`s** against the same `country` table using two distinct **table aliases**—`r` joining `r.country_id = t.reporter_country_id` for the reporter, and `p` joining `p.country_id = t.partner_country_id` for the partner. After filtering `r.iso3 = 'IND'`, `GROUP BY` collapses the bilateral product rows and the **`SUM()` aggregate function** totals export volume, returning the United States, UAE, China, and Saudi Arabia.
  >
  > **Query 4** finds countries whose 2023 imports exceed the global average. It uses a **nested subquery** inside a **`HAVING` clause**. The inner **derived table** first groups `trade_observation` by `reporter_country_id` to compute each nation's import total; the outer subquery computes `AVG(country_total)`; and **`HAVING`** filters the outer grouped countries. We must use `HAVING` rather than `WHERE` because `WHERE` filters individual tuples *before* `GROUP BY`, whereas `HAVING` filters aggregated groups *after* `GROUP BY`.
  >
  > **Query 5** queries our **SQL View** `vw_top_trade_partners` to return India's top three export partners in 2023. Views provide **logical data independence** and encapsulate a **Window Function**: `RANK() OVER (PARTITION BY reporter_country_id, period_year, flow_direction ORDER BY SUM(trade_value_usd) DESC)`. Unlike `GROUP BY`, which collapses rows, a window function computes a ranking within each partition while keeping every partner row intact.

---

### `5:35 – 6:40` | Trigger, Temporal Function & ACID Simulation (`psql` — Q6, Q8, Q9)
- **On Screen / Action:**  
  Clear screen in `psql`. Paste and run:
  1. **Query 6:** `SELECT` current US-China smartphone tariff (`0.15`), `UPDATE ... SET tariff_rate = 0.30`, then `SELECT` from `tariff_audit` showing `operation = 'U'`, `old_tariff_rate = 0.150000`, `new_tariff_rate = 0.300000`, `changed_by = postgres`.
  2. **Query 8:** `SELECT * FROM get_effective_tariff_rate(1, 2, 1, DATE '2023-06-01');` showing `tariff_rate = 0.300000`, `scope = PREFERENTIAL`.
  3. **Query 9:** `SELECT run_tariff_scenario(1, -0.5, '1.0');` then `SELECT ... FROM vw_scenario_comparison WHERE run_id = ...` showing India → China HS `8517`, `$18.90B` → `$18.15B`, revenue `$5.45B`.
- **Narration (Aayush):**  
  > Next are our three procedural DBMS features.
  >
  > First, **Query 6** demonstrates our **`AFTER INSERT OR UPDATE OR DELETE FOR EACH ROW` trigger**, `trig_tariff_policy_audit`. When I run an `UPDATE` raising the US smartphone tariff on China from `15%` to `30%`, the trigger automatically fires inside the same transaction, reading the **`OLD` and `NEW` row transition variables** and `current_user` to insert an immutable audit record into `tariff_audit`—with zero application code.
  >
  > Second, **Query 8** calls our temporal stored function `get_effective_tariff_rate(1, 2, 1, '2023-06-01')`. It evaluates a **half-open date interval**—`effective_from <= as_of_date` and `(effective_to IS NULL OR as_of_date < effective_to)`—and uses a **`UNION ALL` with `ORDER BY scope DESC LIMIT 1`** so a partner-specific rate (tagged `'PREFERENTIAL'` in the schema because `exporter_country_id IS NOT NULL`) always takes precedence over the general MFN rate (`exporter_country_id IS NULL`).
  >
  > Third, **Query 9** executes our PL/pgSQL procedure `run_tariff_scenario(1, -0.5, '1.0')` inside an **ACID transaction**. Using baseline imports $M_0$ and constant-elasticity formula $M_1 = M_0 ((1+t_1)/(1+t_0))^\varepsilon$, it projects India's smartphone imports from China dropping from `$18.90 billion` to `$18.15 billion`, generating `$5.45 billion` in customs revenue—all persisted in `simulation_run` and `simulation_result` and queried cleanly through the 5-table join view `vw_scenario_comparison`. Now **Aditya** will demonstrate the live web application.

---

## PART 4 — Member 2: Aditya Kumar (`6:40 – 8:50` | 2 min 10 sec)

### `6:40 – 8:20` | Live Deployed Application Walkthrough (Every Page Linked to DBMS)
- **On Screen / Action (Browser at `https://global-trade-analytics-and-tariff-s.vercel.app/`):**  
  Move through the sidebar top-to-bottom smoothly (~12–15 seconds per screen):
  1. **`/` (Command Globe) → click `Open dashboard`:** Navigate to **`/dashboard`**. Keep `United States of America (USA)` (`2020–2023`), point at the KPI cards, Multi-Year Trade Balance chart, Top 5 Export/Import Partner bar charts, and scroll briefly to the **`get_yoy_growth`** chart at the bottom.
  2. **Sidebar → `World Map` (`/map`):** Hover over `India` or `China` or `United States` to show the tooltip & trade arcs.
  3. **Sidebar → `Trade Explorer` (`/trade`):** Filter `Reporter Economy = India (IND)`, `Partner Economy = China (CHN)`, `Harmonized Product = HS 8517`, click **Filter**. Point at the subtitle `Normalized 3NF Table: trade_observation` and the resolved country/product badges.
  4. **Sidebar → `Tariff History` (`/tariffs`):** Keep `Importer = United States (USA)`, `Product = HS 8517`, set `Effective Date Filter = 2023-06-01`, click **Look Up Tariff** (then clear date briefly or point out `Preferential` vs `MFN / General` badges and `Current (Active)`).
  5. **Sidebar → `Tariff Simulator` (`/simulator`):** Under **2. Select Scenario & Execute Simulation Engine**, choose `#1: India Electronics Tariff Hike (Base: 2022)`, leave elasticity `-0.5`, click **Run Tariff Simulation**. Show the computed $M_0, M_1, R_0, R_1$ result table below.
  6. **Sidebar → `Scenario Compare` (`/compare`):** Enter `1, 2` in Run IDs, click **Execute Comparison**, show the `Import Value Deviation` and `Fiscal Revenue Impact` bar charts plus the `Multi-Run Detailed Metrics View` table.
  7. **Sidebar → `Admin / DBMS / DuckDB` (`/admin`):** Click **Re-Sync DuckDB**, point at `Columnar Rows In-Memory`, `Sync Latency`, and the **Herfindahl-Hirschman Index (HHI)** partner breakdown table, then scroll briefly to **Ingestion Batches** (`ingestion_batch`).

- **Narration (Aditya):**  
  > Let us see all of these DBMS concepts working live in our deployed React, FastAPI, and Neon PostgreSQL application—which expands our 30-economy curated baseline to 217 World Bank economies via the real-data ETL pipeline.
  >
  > Opening the **Dashboard**, selecting the **United States** queries `/api/analytics/trade-balance`—using **conditional aggregation (`SUM(CASE WHEN flow_direction = 'EXPORT' ...)` )** for exports, imports, and net balance—while the **Top 5 Partners** charts call the `RANK() OVER (...)` window query, and the bottom chart invokes our stored function `get_yoy_growth()`.
  >
  > Switching to **World Map**, hovering over any economy renders bilateral trade balances and partner flows fetched from those same aggregated endpoints.
  >
  > Next, in **Trade Explorer**, I filter `Reporter = India`, `Partner = China`, `Product = HS 8517`. Under the hood, FastAPI queries the normalized `trade_observation` table using our composite B-tree index `idx_trade_reporter_year_flow` with `LIMIT/OFFSET` pagination, while resolving foreign key IDs via `country` and `product` lookup maps.
  >
  > Moving to **Tariff History**, when I specify an **Effective Date** like `2023-06-01` and click **Look Up Tariff**, the backend invokes `get_effective_tariff_rate()`, leveraging our `idx_tariff_scope_dates` index to distinguish partner-specific overrides from general MFN rates without overwriting historical rows.
  >
  > In **Tariff Simulator**, I select stored scenario `#1: India Electronics Tariff Hike` with elasticity `-0.5` and click **Run Tariff Simulation**. This executes `run_tariff_scenario()` atomically in PostgreSQL, computing $M_1$, $R_0$, and $R_1$ into `simulation_result` while leaving official `tariff_policy` data untouched.
  >
  > In **Scenario Compare**, entering Run IDs `1, 2` queries the multi-table join view `vw_scenario_comparison`—joining `tariff_scenario`, `simulation_run`, `simulation_result`, `country` twice, and `product`—to visualize import and revenue shifts side-by-side, along with heterogeneity warnings if baseline periods differ.
  >
  > Finally, on **Admin / DBMS / DuckDB**, we showcase **HTAP (Hybrid Transactional/Analytical Processing)**. Clicking **Re-Sync DuckDB** replicates PostgreSQL rows into DuckDB's in-memory columnar `fact_trade` table in milliseconds, computing the **Herfindahl-Hirschman Market Concentration Index (`HHI`)** via a `CROSS JOIN` and `POW(market_share_pct, 2)`. Below that, the **Ingestion Batches** table reads `ingestion_batch` joined with `data_source` to audit ETL record counts and rejection rates.

---

### `8:20 – 8:50` | Conclusion, Learning Outcomes & Limitations
- **On Screen / Action:**  
  Stay on `/admin` briefly (`3 sec`), then switch to **Closing Slide** (Key Learning Outcomes, Limitations, GitHub Repo & Live App URLs).
- **Narration (Aditya):**  
  > To conclude, we built a normalized 13-table PostgreSQL database with views, temporal functions, audit triggers, and atomic simulation procedures, paired with DuckDB OLAP analytics, a FastAPI backend, and a React frontend. Through this project we deepened our understanding of ER modeling, 1NF-to-BCNF normalization, join execution, window functions, and ACID transactions. Our main limitations are the 30-economy curated baseline dataset, a single constant-elasticity model, manual DuckDB resynchronization, and the absence of user authentication. Thank you for watching—the repository and live application links are included in our report.

---

## Quick Viva / Q&A Cheat-Sheet (In Case Faculty Asks Follow-Ups)

| Likely Faculty Question | Concise Answer Backed by Your Code |
|---|---|
| *Where is a self-join / multi-table join happening?* | `trade_observation` joins `country` **twice** (`r` on `reporter_country_id`, `p` on `partner_country_id`) in `vw_top_trade_partners` and Q2; `vw_scenario_comparison` joins 5 tables (`tariff_scenario`, `simulation_run`, `simulation_result`, `country` ×2, `product`). |
| *Why is `tariff_policy.exporter_country_id` nullable?* | `NULL` models a general **MFN (Most-Favoured-Nation)** rate applicable to all partners; non-`NULL` models a bilateral/preferential override. |
| *Why did Q8 show `scope = PREFERENTIAL` for a 30% US-China tariff?* | In `get_effective_tariff_rate()`, the non-`NULL` `exporter_country_id` branch is tagged `'PREFERENTIAL'` to indicate **bilateral override precedence** over `'MFN'` (`ORDER BY scope DESC LIMIT 1`), regardless of whether the bilateral duty is lower (FTA) or higher (Section 301). |
| *Why `HAVING` instead of `WHERE` in Query 4?* | `WHERE` filters individual tuples before grouping; `HAVING` filters aggregated country groups *after* `GROUP BY` and `SUM()`. |
| *Why isn't `tariff_audit.tariff_policy_id` a Foreign Key?* | Deliberate design choice in `schema.sql`: if a row in `tariff_policy` is deleted (`ON DELETE`), the `AFTER DELETE` audit trail in `tariff_audit` must survive intact. |
| *How do you guarantee a simulation never partially commits?* | `run_tariff_scenario()` is a PL/pgSQL function executing inside a single PostgreSQL transaction; its `EXCEPTION WHEN OTHERS` handler rolls back partial inserts on failure (`tests/sql_integrity_tests.sql` Test 8). |
