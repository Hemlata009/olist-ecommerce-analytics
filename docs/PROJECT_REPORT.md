# Project report: what was built and how it was verified

Olist e-commerce analytics, built from the frozen scope in `docs/scope_v1.md` following `docs/GOAL.md`. Everything ran locally. Nothing was pushed and there is no git remote.

## 1. Outcome

| # | Done criterion | Result | Proof |
|---|---|---|---|
| 1 | Notebooks 01, 02, 03 run top to bottom | Pass | `jupyter nbconvert --to notebook --execute --inplace notebooks/<n>.ipynb` exit 0 for each |
| 2 | 9-table star schema in data/processed, loaded into local PostgreSQL `olist` | Pass | 9 CSVs; row counts match in psql |
| 3 | Python vs SQL vs DAX replica reconciliation, zero differences | Pass | `python scripts/reconcile.py`: 37 views, 82 columns, 82 match, 0 differences |
| 4 | Sum of item price equals K1 before and after every join | Pass | 13,221,498.11 at every step (`reports/results/p2_revenue_join_checks.csv`) |
| 5 | Every scope_v1 deliverable exists and is non-empty | Pass | 24 files checked |
| 6 | Every SQL query has a business-question header | Pass | `python scripts/check_sql_headers.py`: 54 queries, 0 missing |
| 7 | Every number in reports and README traces to a saved result | Pass | `python scripts/check_numbers.py`: 0 untraced |
| 8 | decigraph validate passes, decisions recorded | Pass | "The decision graph is valid." |
| 9 | Git clean, local commits only, no remote, data/raw ignored | Pass | 0 remotes; .gitignore line 1 |
| 10 | README reproduce steps work from a clean clone | Pass | `bash scripts/reproduce.sh` ended ALL STEPS PASSED |

## 2. Data model

Four fact tables and five dimensions.

| Table | Rows |
|---|---|
| fact_orders | 99,441 |
| fact_order_items | 112,650 |
| fact_payments | 103,886 |
| fact_reviews | 98,673 |
| dim_customer | 99,441 |
| dim_seller | 3,095 |
| dim_product | 32,951 |
| dim_date | 852 |
| dim_geography | 19,177 |

Key design rules:
- Items and payments are aggregated to order level before joining (rule R2). Joining raw payments or raw reviews inflates revenue.
- Negative controls prove the check works: raw payment rows give 13,813,963.68 and raw reviews give 13,279,836.59, against the correct K1 of 13,221,498.11.
- Geolocation (about 1M points) is reduced to one row per zip prefix: mean coordinates, most frequent city and state, read in 200k-row chunks.

## 3. KPI definitions (K1 to K17)

Full text in `docs/kpi_definitions.md`. Main conventions:
- Revenue counts delivered orders only, item price without freight.
- K4 month-over-month window is 2017-01 to 2018-08; first MoM value is 2017-02.
- On-time compares calendar dates; delay is in whole days; delivery_days is fractional.
- K13/K14 cover all reviewed orders, one review per order (latest answer timestamp, ties by review_id).
- RFM uses NTILE(5) on recency and monetary, with a customer_unique_id tie-break, frequency buckets 1/2/3+, and 6 named segments.

## 4. Reconciliation

`scripts/reconcile.py` compares three independent implementations: Python (`scripts/kpis.py`), SQL (`sql/kpi_queries.sql`, run read-only) and a Python replica of the DAX measures (`scripts/dax_replica.py`). Tolerances: counts exact, money 0.01, ratios and day averages 1e-6. Output: `reports/results/reconciliation.csv` and `reconciliation_summary.json`.

## 5. Bugs found and fixed

| Problem | Root cause | Fix |
|---|---|---|
| K7 ranks differed between Python and SQL | Float noise in Python sums broke ties differently | Round revenue to cents before ranking; regression test added |
| Power BI category slicer would give a wrong K3 | dim_product filters only fact_order_items (single-direction relationships) | Removed the category slicer; added a slicer-scope table to the build guide |
| Report said late deliveries "drive" unhappiness | Causal wording from an association | Reworded: late orders are 6.7% of reviewed timed deliveries but 32.5% of their 1 and 2 star reviews (association) |
| Decision graph missing links and decisions | Gaps found in review | Added decisions and depends_on links |

## 6. Deliverables map

| Area | Files |
|---|---|
| Pipeline | scripts/common.py, kpis.py, reconcile.py, nbtools.py, make_nb01-03.py, reproduce.sh |
| Notebooks | notebooks/01_exploration, 02_cleaning, 03_eda_analysis (.ipynb) |
| SQL | sql/schema.sql, load.sh, kpi_queries.sql (37 queries), business_analysis.sql (17 queries) |
| Power BI | powerbi/data (10 CSVs), dax_measures.dax, model_and_relationships.md, build_guide.md, theme_light/dark.json, check_page_expected_values.csv (46 rows) |
| Excel | excel/olist_validation_kpi.xlsx, pivot_and_power_query_guide.md |
| Reports | reports/data_quality_report.md, business_insights.md (8 findings), recommendations.md, executive_summary.md, results/, figures/ (21 PNGs) |
| Docs | docs/scope_v1.md, GOAL.md, kpi_definitions.md, data_dictionary.md, schema.mmd/png, PROGRESS.md |
| Tests | tests/test_star_schema.py, test_kpis.py (13 pass) |
| Decisions | .decisions/ (decigraph) |

## 7. Statistics used

Only Spearman correlation, Mann-Whitney U and a descriptive 500-resample bootstrap interval. No ML. Findings are worded as associations. Rankings use minimum volumes (sellers 50 orders, states 300 timed orders or 500 reviews, categories 200 reviews).

## 8. Not verified or limited

| Item | Why |
|---|---|
| DAX in Power BI Desktop | Desktop is Windows-only; DAX logic checked via the Python replica |
| Excel formulas in Microsoft Excel | Checked with a LibreOffice headless full recalculation (51 status cells OK) |
| PBIP/TMDL | Not generated; cannot be validated on macOS |
| Excel pivots | Need UI clicks |
| data_quality_report.md in check_numbers | Skipped by the checker; generated by notebook 02 from saved p1_*/p2_* results |
| Decisions | 29 in the graph, all agent-made and unconfirmed |

## 9. Owner-only steps

1. Build the Power BI report from powerbi/build_guide.md and compare the check page with check_page_expected_values.csv.
2. Build the Excel pivots from excel/pivot_and_power_query_guide.md.
3. Run `decigraph confirm` on the proposed decisions.

## 10. Reproduce

See README.md. Short version: create the venv, install requirements.txt, place the Olist CSVs in data/raw, then `bash scripts/reproduce.sh`. The load step writes only to the local `olist` database.
