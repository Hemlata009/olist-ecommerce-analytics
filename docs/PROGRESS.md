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
| `decigraph confirm` on the agent-accepted and proposed decisions | `decigraph list` |

## Not verified

| Item | Why |
|---|---|

## 2026-12-01 Windows follow-up (Excel and Power BI)

| Item | Status | Gate (command and result) |
|---|---|---|
| Excel pivots P1-P6 + Pivot_Checks, workbook verified in Microsoft Excel | done | `python scripts/excel_pivots.py`: 211 status cells, 0 not OK |
| Power BI project generated (TMDL + PBIR) | done | `python scripts/validate_pbip.py`: 58 JSON files, 0 schema errors; TMDL parses (13 tables, 57 measures, 12 relationships) |
| Power BI DAX checked in Power BI Desktop | done | `python scripts/pbi_verify.py --refresh`: 51 of 51 check rows OK, 46 visual queries OK, row counts match |
| One-command Windows run | done | `scriptsun_bi.ps1 -Desktop` ends ALL BI STEPS PASSED; pytest 17 passed |

Left: `decigraph confirm` (owner). Publishing to the Power BI Service needs an organisational account (owner).
