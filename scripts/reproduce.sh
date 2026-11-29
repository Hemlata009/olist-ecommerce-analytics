#!/usr/bin/env bash
# Rebuilds every result from data/raw. Run from the repository root after the setup steps in README.md.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
NB=".venv/bin/jupyter nbconvert --to notebook --execute --inplace"
for f in data/raw/olist_orders_dataset.csv data/raw/olist_geolocation_dataset.csv; do [ -f "$f" ] || { echo "missing $f: put the 9 Kaggle CSVs in data/raw/"; exit 1; }; done
echo "== notebooks 01, 02"; $NB notebooks/01_exploration.ipynb; $NB notebooks/02_cleaning.ipynb
echo "== tests"; $PY -m pytest -q tests
echo "== PostgreSQL load (local database olist)"; bash sql/load.sh
echo "== SQL header check"; $PY scripts/check_sql_headers.py
echo "== business SQL"; $PY scripts/run_business_sql.py
echo "== notebook 03"; $NB notebooks/03_eda_analysis.ipynb
echo "== Power BI export and assets"; $PY scripts/export_powerbi.py; $PY scripts/make_powerbi_assets.py
echo "== reconciliation (Python vs SQL vs DAX replica)"; $PY scripts/reconcile.py
echo "== Excel"
$PY scripts/build_excel.py
if command -v soffice >/dev/null; then
  $PY scripts/verify_excel.py
  $PY scripts/build_excel.py reports/results/excel_recalc_values.json
  $PY scripts/verify_excel.py
else echo "soffice not found: Excel formulas not verified"; fi
echo "== reports"; $PY scripts/make_reports.py; $PY scripts/check_numbers.py
echo "ALL STEPS PASSED"
