# Power BI model and relationships

Source: the ten CSVs in `powerbi/data/` (nine star-schema tables plus `rfm_customer`), produced by `scripts/export_powerbi.py`. Load them with Get Data > Text/CSV (or a folder parameter) and keep every column type as detected except: zip prefix columns as Text, `*_ts` as Date/Time, `date` and `month_start` as Date.

## Tables

| Table | Role | Grain | Key |
|---|---|---|---|
| fact_orders | Fact | order | order_id |
| fact_order_items | Fact | order item | order_id + order_item_id |
| fact_payments | Fact | payment row | order_id + payment_sequential |
| fact_reviews | Fact | one review per order | order_id |
| dim_customer | Dimension | customer_id | customer_id |
| dim_seller | Dimension | seller | seller_id |
| dim_product | Dimension | product | product_id |
| dim_date | Dimension (mark as date table on `date`) | day | date_key |
| dim_geography | Dimension | zip prefix | zip_code_prefix |
| rfm_customer | Derived dimension | customer_unique_id | customer_unique_id |

## Relationships (one side to many side, single direction)

| From (one) | To (many) | Active | Why |
|---|---|---|---|
| dim_date[date_key] | fact_orders[purchase_date_key] | yes | Time axis is purchase date (K1-K4) |
| dim_date[date_key] | fact_orders[delivered_date_key] | no | Use USERELATIONSHIP for delivery-date views |
| dim_date[date_key] | fact_orders[estimated_date_key] | no | Same, estimated date |
| dim_customer[customer_id] | fact_orders[customer_id] | yes | State, city slicers |
| fact_orders[order_id] | fact_order_items[order_id] | yes | Orders filter their items (status, month, state reach items) |
| fact_orders[order_id] | fact_payments[order_id] | yes | Payments never join items directly, so no inflation |
| fact_orders[order_id] | fact_reviews[order_id] | yes | One review per order, so this is 1:1; keep it single direction |
| dim_product[product_id] | fact_order_items[product_id] | yes | Category slicers |
| dim_seller[seller_id] | fact_order_items[seller_id] | yes | Seller slicers |
| dim_geography[zip_code_prefix] | dim_customer[customer_zip_code_prefix] | yes | Map visuals by customer location |
| dim_geography[zip_code_prefix] | dim_seller[seller_zip_code_prefix] | no | Power BI allows one active path; seller maps use USERELATIONSHIP |
| rfm_customer[customer_unique_id] | dim_customer[customer_unique_id] | yes | One RFM row to many customer_id rows of the same person |

Rules that keep numbers right:

- No bidirectional filters. Filters on a seller or product reach order items but not orders, so seller-grain measures push order ids onto `fact_orders` with TREATAS (see `dax_measures.dax`).
- Never put `fact_payments` and `fact_order_items` in one visual without `fact_orders` fields in between; each is aggregated through its own relationship.
- K4 needs `dim_date` to be a complete, marked date table (it is: 2016-09-01 to 2018-12-31, no gaps).
- `dim_seller[Seller Revenue]` and `dim_seller[Revenue Rank]` are calculated columns (formulas at the top of `dax_measures.dax`).

## PBIP / TMDL project (generated)

`scripts/make_pbip.py` writes `powerbi/OlistAnalytics.pbip`: the semantic model as TMDL (`OlistAnalytics.SemanticModel/definition/`, tables, relationships and measures exactly as above, measures read from `dax_measures.dax`) and the report as PBIR (`OlistAnalytics.Report/definition/`, one folder per page and visual). Do not edit the generated files by hand: change `dax_measures.dax` or the generator and rerun it, so the text stays diffable in git.

- Data source: every table reads `DataFolder & "<table>.csv"`. `DataFolder` is a model parameter holding the absolute path of `powerbi/data/` on the machine that generated the project; change it in Transform data > Manage parameters (keep the trailing backslash) or rerun the generator after moving the repository.
- `discourageImplicitMeasures` is on: every visual uses a named measure, so no visual can silently sum a key or a rate.
- `check_expected` (from `check_page_expected_values.csv` plus report-helper rows) and `new_vs_repeat` (from the SQL result) are small helper tables with no relationships.
- `scripts/validate_pbip.py` checks every report JSON file against the Microsoft schema it names and parses the model with Microsoft's TmdlSerializer before Power BI Desktop opens it.

## How DAX parity is verified (R1)

1. `scripts/dax_replica.py` re-implements every measure in `dax_measures.dax` over these CSVs using the same filter logic and BLANK rules; `scripts/reconcile.py` compares it with Python and SQL (see `reports/results/reconciliation.csv`).
2. The hidden Check page shows every measure, computed by Power BI, next to its expected value with a status column; the generated `[Check Actual]` measure evaluates each row under its own filter.
3. `scripts/pbi_verify.py --refresh` (Windows, Power BI Desktop open) refreshes the model and runs the same comparison plus one query per visual through ADOMD.NET: `reports/results/powerbi_dax_check.csv`, `powerbi_visual_smoke.csv`, `powerbi_verification.json`.
