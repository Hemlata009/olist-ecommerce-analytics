# Progress

All seven phases are built and verified locally. Nothing has been pushed; there is no remote.

| Phase | Status | Last gate (command and result) |
|---|---|---|
| 1 Exploration and docs | done | `jupyter nbconvert --execute notebooks/01_exploration.ipynb` exit 0 |
| 2 Cleaning | done | 02_cleaning exit 0; `pytest tests` 13 passed |
| 3 PostgreSQL and SQL | done | `scripts/reconcile.py` 82 of 82 columns match; `scripts/check_sql_headers.py` 54 queries ok |
| 4 Python EDA | done | 03_eda_analysis exit 0; 21 charts in reports/figures |
| 5 Power BI and Excel | done | reconcile with DAX replica 82 of 82; `scripts/verify_excel.py` 51 status cells OK |
| 6 Insights | done | `scripts/check_numbers.py` 0 untraced numbers |
| 7 README and polish | done | clean clone at commit 2c68a94: `bash scripts/reproduce.sh` ended ALL STEPS PASSED, README and reports byte-identical to the main repo |

## Left / next

Nothing blocks the build. The owner-only steps below remain.

## Owner-only steps

| Step | Where |
|---|---|
| Build the Power BI report (3 pages and the check page) and compare the check page with the expected values | powerbi/build_guide.md, powerbi/check_page_expected_values.csv |
| `decigraph confirm` on the agent-accepted and proposed decisions | `decigraph list` |

## Not verified

| Item | Why |
|---|---|
| DAX inside Power BI Desktop | Desktop is Windows-only; DAX logic is verified through scripts/dax_replica.py, not by the DAX engine |
| PBIP / TMDL | Not generated: cannot be opened or validated on macOS (see powerbi/model_and_relationships.md) |

## 2026-12-01 Windows follow-up

| Item | Status | Gate |
|---|---|---|
| Excel pivots P1-P6 + Pivot_Checks, verified in Microsoft Excel | done | `python scripts/excel_pivots.py`: 211 status cells, 0 not OK |
| Power BI PBIP report | next | |
