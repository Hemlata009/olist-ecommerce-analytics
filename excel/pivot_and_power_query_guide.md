# Excel: pivots and Power Query guide

**Pivots are now scripted (2026-12-01):** on Windows with Microsoft Excel, run `python scripts/build_excel.py` then `python scripts/excel_pivots.py`. It builds sheets P1 to P6 exactly as in the table below, a live `Pivot_Checks` sheet (GETPIVOTDATA vs the KPI sheet and saved results), recalculates in Excel and writes `reports/results/excel_verification.json`. The table stays as the specification.

The workbook `olist_validation_kpi.xlsx` already holds live KPI, validation and XLOOKUP sheets (verified by `scripts/verify_excel.py`). The pivots below are for exploration and are not scripted; build them from the `Orders`, `Items` and `Reviews` sheets, then compare totals with the `KPI` sheet.

## Pivots to build

| Pivot | Source | Rows | Columns | Values | Filter | Must equal |
|---|---|---|---|---|---|---|
| Revenue by order status | Items | order_status | (none) | Sum of price | order_status = delivered | KPI!C2 (K1) |
| Revenue by category | Items | product_category_english | (none) | Sum of price, Show values as % of column total | order_status = delivered | Category sheet share column |
| Orders and revenue by state | Orders | customer_state | (none) | Count of order_id, Sum of items_price | order_status = delivered | State sheet K1 |
| Late rate by state | Orders | customer_state | (none) | Average of a helper column `is_late` (=IF(days_vs_estimate="","",--(days_vs_estimate>0))) | order_status = delivered | Late rate by state in `reports/results/eda_late_by_state.csv` |
| Score distribution | Reviews | review_score | (none) | Count of order_id, % of grand total | none | `reports/results/eda_score_distribution.csv` |
| Cancellation rate by month | Orders | year_month | order_status | Count of order_id, % of row total | none | `reports/results/p1_*` / K12 |

Rules: never add a text-heavy column to the Values area, refresh after any sheet edit, and keep the order_status = delivered filter on every revenue pivot (K1 definition).

## Power Query: rebuild the data from the CSVs

1. Data > Get Data > From File > From Folder, point to `powerbi/data/`, Transform.
2. Keep `fact_orders.csv`, `fact_order_items.csv`, `fact_reviews.csv`, `dim_customer.csv`, `dim_product.csv`; open each with the Csv.Document step Excel creates and set types: dates (`*_ts`) as Date/Time, `delivery_days` and `days_vs_estimate` as Decimal Number, zip prefixes as Text.
3. Orders sheet: merge `fact_orders` with `dim_customer` on customer_id (Left Outer) and expand customer_state; add column year_month = Date.ToText([purchase_ts], "yyyy-MM"). Do not merge items or payments into this query.
4. Items sheet: merge `fact_order_items` with `fact_orders` (order_status) and `dim_product` (product_category_english), both Left Outer on their keys.
5. Check row counts in the query editor against `Data_Checks` (99,441 orders, 112,650 items, 98,673 reviews). A higher count after a merge means a many-to-many join slipped in: stop and fix it, because it inflates revenue.
6. Close & Load To > Table (or only Connection and Data Model for pivots).

## What was not verified

Pivots and all workbook formulas are verified by a full recalculation in Microsoft Excel 16 (`scripts/excel_pivots.py`: 211 status cells, 0 not OK). Power Query steps above are still a manual guide.
