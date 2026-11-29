#!/usr/bin/env bash
# Creates the local database olist if missing, applies schema.sql, loads data/processed/*.csv.
# Writes only to the local olist database (pre-authorised in docs/GOAL.md). Re-runnable.
set -euo pipefail
cd "$(dirname "$0")/.."
export PGHOST="${PGHOST:-localhost}" PGPORT="${PGPORT:-5432}"
DB=olist
psql -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='$DB'" | grep -q 1 || psql -d postgres -c "CREATE DATABASE $DB"
psql -d $DB -v ON_ERROR_STOP=1 -q -f sql/schema.sql
for t in dim_geography dim_customer dim_seller dim_product dim_date fact_orders fact_order_items fact_payments fact_reviews; do
  cols=$(head -1 data/processed/$t.csv)
  psql -d $DB -v ON_ERROR_STOP=1 -q -c "\\copy $t ($cols) FROM 'data/processed/$t.csv' WITH (FORMAT csv, HEADER true)"
done
for t in dim_geography dim_customer dim_seller dim_product dim_date fact_orders fact_order_items fact_payments fact_reviews; do
  psql -d $DB -At -c "SELECT '$t', count(*) FROM $t"
done
