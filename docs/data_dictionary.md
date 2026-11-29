# Data dictionary

Star schema in `data/processed/` (CSV, built by `notebooks/02_cleaning.ipynb`) and `sql/schema.sql` (PostgreSQL). Raw column typos (`lenght`) are fixed; timestamps end in `_ts`. Row counts are in `reports/data_quality_report.md`.

## fact_orders (grain: one row per order)

| Column | Type | Meaning |
|---|---|---|
| order_id | text PK | Order |
| customer_id | text FK dim_customer | Per-order customer key |
| order_status | text | delivered, shipped, canceled, unavailable, invoiced, processing, created, approved |
| purchase_ts, approved_ts, carrier_ts, delivered_customer_ts, estimated_delivery_ts | timestamp | Order lifecycle; estimated has no time part |
| purchase_date_key, delivered_date_key, estimated_date_key | int FK dim_date | yyyymmdd, null when the timestamp is null |
| item_count | int | Items in the order (0 when none) |
| items_price | numeric | Sum of item price |
| freight_total | numeric | Sum of item freight |
| payment_total | numeric | Sum of payment_value, null when the order has no payment |
| payment_rows | int | Payment rows for the order |
| payment_variance | numeric | payment_total - items_price - freight_total, null without payment |
| is_delivered | bool | status delivered |
| delivery_days | numeric | Fractional days purchase to customer delivery; delivered orders with a date only |
| days_vs_estimate | int | Calendar days delivered - estimated; negative is early; same scope |
| is_late | bool | days_vs_estimate > 0; null when no delivery date |

## fact_order_items (grain: order item)

| Column | Type | Meaning |
|---|---|---|
| order_id, order_item_id | PK | Item line |
| product_id, seller_id | FK | Product and seller |
| shipping_limit_ts | timestamp | Seller shipping deadline |
| price, freight_value | numeric | BRL |

## fact_payments (grain: payment row)

| Column | Type | Meaning |
|---|---|---|
| order_id, payment_sequential | PK | Payment row |
| payment_type | text | credit_card, boleto, voucher, debit_card, not_defined |
| payment_installments | int | Instalments |
| payment_value | numeric | BRL |

## fact_reviews (grain: one review per order, latest by answer timestamp)

| Column | Type | Meaning |
|---|---|---|
| order_id | text PK | Reviewed order |
| review_id | text | Raw review id (not unique across orders) |
| review_score | int | 1 to 5 |
| has_comment_title, has_comment_message | bool | Text present (text not stored) |
| review_creation_ts, review_answer_ts | timestamp | Survey sent and answered |
| reviews_for_order | int | Raw reviews that existed for the order before keeping one |

## dim_customer (grain: customer_id)

| Column | Meaning |
|---|---|
| customer_id PK | Per-order id |
| customer_unique_id | The person; use for repeat and RFM |
| customer_zip_code_prefix FK dim_geography, customer_city, customer_state | Location |

## dim_seller

| Column | Meaning |
|---|---|
| seller_id PK, seller_zip_code_prefix FK dim_geography, seller_city, seller_state | Seller and location |

## dim_product

| Column | Meaning |
|---|---|
| product_id PK | Product |
| product_category_name | Portuguese name, null kept null |
| product_category_english | Translated; `unknown` when category missing; untranslated categories keep the Portuguese name |
| name_length, description_length, photos_qty | Listing attributes (typos fixed) |
| weight_g, length_cm, height_cm, width_cm | Physical attributes, null left null |

## dim_date (calendar 2016-09-01 to 2018-12-31)

| Column | Meaning |
|---|---|
| date_key PK | yyyymmdd |
| date, year, quarter, month, month_name, year_month, month_start | Calendar fields; year_month looks like 2017-01 |
| day_of_week (1 = Monday), day_name, is_weekend | Weekday fields |
| is_complete_month | True for 2017-01 to 2018-08 (K4 window) |

## dim_geography (grain: zip prefix)

| Column | Meaning |
|---|---|
| zip_code_prefix PK | 5-digit prefix |
| lat, lng | Mean of all geolocation points for the prefix |
| city, state | Most frequent values for the prefix |
| geo_points | Raw rows aggregated |

## Raw tables not carried over

`product_category_name_translation` is folded into dim_product; `olist_geolocation` is aggregated into dim_geography.
