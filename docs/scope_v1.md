# Project scope v1.0 (FROZEN 2026-11-29)

E-Commerce Marketplace Operations & Customer Experience Analytics, on the Olist Brazilian E-Commerce dataset (olistbr/brazilian-ecommerce on Kaggle). Built on macOS. Changes to anything below need a written change request, a version bump and a decision node (see `.decisions/`).

## Business questions

| ID | Area | Question | KPI |
|---|---|---|---|
| A1 | Performance | Revenue, orders and basket size trend | K1 K2 K3 |
| A2 | Performance | Month-over-month growth | K4 |
| A3 | Performance | Category contribution | K5 |
| A4 | Performance | Region (customer state) contribution | K6 |
| A5 | Performance | Seller revenue concentration | K7 |
| B1 | Operations | Delivery time and where it is slowest | K8 |
| B2 | Operations | On-time vs late share and how late | K9 K10 K11 |
| B3 | Operations | Cancellations by seller and state | K12 |
| B4 | Operations | Sellers and states with most late deliveries | K10 K11 |
| C1 | Customer | Review score and distribution | K13 K14 |
| C2 | Customer | Delivery delay vs review score (association only) | K13 + tests |
| C3 | Customer | Repeat purchase | K15 |
| C4 | Customer | RFM segments | K16 |
| C5 | Customer | Satisfaction by region and category | K17 |

## KPIs (full definitions go in docs/kpi_definitions.md)

| ID | KPI | Definition |
|---|---|---|
| K1 | Revenue | Sum of item price (no freight), orders with status delivered, dated by purchase timestamp |
| K2 | Orders | Distinct delivered orders |
| K3 | AOV | K1 / K2 |
| K4 | MoM growth | (K1 this month - K1 prior month) / K1 prior month; incomplete months flagged and excluded |
| K5 | Category share | Category K1 / total K1 (English names) |
| K6 | Region share | State K1 / total K1 (customer state) |
| K7 | Seller concentration | Seller K1 / total K1, top-10 share, cumulative curve |
| K8 | Delivery time | Days from purchase to customer delivery, delivered orders with a delivery date |
| K9 | On-time rate | Delivered on or before estimated date / delivered orders with a delivery date |
| K10 | Late rate | 1 - K9 |
| K11 | Average delay | Mean days past estimated date, late orders only |
| K12 | Cancellation rate | Orders with status canceled / all orders |
| K13 | Avg review score | Mean score, one review per order (latest by answer timestamp) |
| K14 | Low-score share | Reviewed orders scoring 1 or 2 / reviewed orders |
| K15 | Repeat purchase rate | Unique customers with 2+ delivered orders / unique customers with 1+ |
| K16 | RFM segment | Recency and monetary quintiles, frequency 1 / 2 / 3+ buckets |
| K17 | Regional satisfaction | K13 by customer state, with review count |

Delay vs score (C2): Spearman correlation and Mann-Whitney test (late vs on-time), reported with effect size and a note that this is association only.

## Input files (data/raw, gitignored)

olist_orders, olist_order_items, olist_order_payments, olist_order_reviews, olist_customers, olist_sellers, olist_products, product_category_name_translation, olist_geolocation (aggregated to one row per zip prefix).

## Star schema

Facts: fact_orders, fact_order_items, fact_payments, fact_reviews. Dimensions: dim_customer, dim_seller, dim_product, dim_date, dim_geography.

## Deliverables

| Folder | Contents |
|---|---|
| data/processed | Cleaned tables and star schema |
| notebooks | 01_exploration, 02_cleaning, 03_eda_analysis, runnable top to bottom |
| sql | schema.sql, load script, business_analysis.sql, kpi_queries.sql (PostgreSQL, business-question header on every query) |
| excel | Validation/KPI workbook (XLOOKUP, KPI sheet, data checks) and a pivot/Power Query guide |
| powerbi | Star-schema CSVs, DAX measures, model and relationships doc, 3-page build guide, PBIP/TMDL if feasible |
| reports | data_quality_report, business_insights (5+ findings), recommendations, executive_summary |
| docs | data_dictionary, schema diagram (Mermaid + PNG), kpi_definitions |
| README.md | Overview, problem, dataset, stack, architecture, questions, KPIs, findings, recommendations, reproduce |

## Dashboards (Power BI, built by the owner from the guides)

1. Executive Overview: tiles K1 K2 K3 K4 K13 K9; monthly revenue, monthly orders, top-10 categories, revenue by state, seller concentration.
2. Operations & Delivery: tiles K8 K9 K10 K11 K12 K2; on-time by month, delivery-time histogram, late rate by state, sellers with most late orders, order status mix, seller table.
3. Customer Experience: tiles K13 K14 K15 and counts; score distribution, score by delivery outcome, score by state, RFM segment sizes, recency vs frequency heatmap, new vs repeat by month, delay vs score box plot, lowest-scoring categories.

Visual rules: one axis per chart, no dual axes; fixed categorical colour order (max 8); status colours reserved for on-time/late with labels; legend on multi-series charts; light and dark both specified.

## Requirements

| ID | Requirement | Check |
|---|---|---|
| R1 | Python, SQL and DAX give the same numbers | Python vs SQL reconciliation (counts exact, money within 0.01 BRL); DAX via Python replica and a Power BI check page |
| R2 | No revenue inflation; payments and items aggregated to order level before joining | Sum of item price equals K1 before and after every join; payment vs price+freight variance reported |
| R3 | Multiple payments, cancelled orders, missing delivery dates, one-to-many joins handled explicitly | Named rule and row-count test per case |
| R4 | No blind dropping of nulls or outliers | Treatment log with business reason |
| R5 | Simple statistics only, no ML, no PySpark | Spearman and Mann-Whitney |
| R6 | Every reported number comes from code that ran | Reports built from saved result tables |
| R7 | Notebooks run top to bottom | nbconvert --execute exits 0 |
| R8 | Every SQL query has a business-question header | Script check |
| R9 | Low memory, no parallel jobs | Geolocation aggregated by zip prefix in chunks |
| R10 | Commit locally after each step, never push | No remote |
| R11 | No database write without explicit consent for that write | Ask before creating and before loading |

## Phases

1 Exploration and docs, 2 Cleaning, 3 PostgreSQL and SQL, 4 Python EDA, 5 Power BI and Excel assets, 6 Insights, 7 README and polish. Each ends with a local commit, a done / left / next summary and a check command. The owner approves before the next phase.

## Confirmed against the data in Phase 1 (does not change scope)

Which months are too thin for K4; how many orders have several reviews; whether RFM frequency buckets suit; which order statuses exist.
