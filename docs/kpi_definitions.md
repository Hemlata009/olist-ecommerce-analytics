# KPI definitions

One definition per KPI, used identically in Python (`scripts/kpis.py`), SQL (`sql/kpi_queries.sql`) and DAX (`powerbi/dax_measures.dax`). Frozen in [scope_v1.md](scope_v1.md); Phase 1 evidence is in `reports/results/p1_*.csv`.

**Shared rules**

| Rule | Value |
|---|---|
| Delivered | `order_status = 'delivered'` (96,478 orders) |
| Revenue unit | Sum of `price` from order items, freight excluded, BRL |
| Order date | Purchase timestamp, month = calendar month of purchase |
| Customer identity | `customer_unique_id` (a `customer_id` is per order) |
| State | Customer state unless stated (seller state is named explicitly) |
| K4 window | Purchase months 2017-01 to 2018-08 (`dim_date.is_complete_month`) |
| Late | Calendar date of delivery after estimated delivery date |
| Money tolerance in reconciliation | 0.01 BRL; counts exact; ratios and day averages 1e-6 |

| ID | KPI | Numerator | Denominator | Filters | How to read it |
|---|---|---|---|---|---|
| K1 | Revenue | Sum of item price | none | Delivered orders; dated by purchase | Product sales recognised on delivery; excludes freight, so it is lower than payment totals |
| K2 | Orders | Count distinct order_id | none | Delivered | Delivered volume; includes the 8 delivered orders with no delivery date |
| K3 | AOV | K1 | K2 | Delivered | Average product value per delivered order, not per payment |
| K4 | MoM growth | K1(month) - K1(prior month) | K1(prior month) | Months in the K4 window; first value 2017-02 | Month-over-month change; months outside the window are shown blank, never as growth |
| K5 | Category share | K1 of category (English name) | Total K1 | Delivered; products without a category are labelled `unknown` | Share of revenue; shares sum to 1 |
| K6 | Region share | K1 of customer state | Total K1 | Delivered | Where buyers are, not where sellers ship from |
| K7 | Seller concentration | K1 of seller; top-10 share = sum of top 10 sellers' K1 | Total K1 | Delivered; rank by revenue desc, seller_id | High values mean reliance on few sellers; cumulative curve gives the Lorenz-style view |
| K8 | Delivery time | Sum of (delivered_customer_ts - purchase_ts) in fractional days | Delivered orders with a delivery date | Delivered, delivery date present | Mean days door to door; median reported beside it because the tail is long |
| K9 | On-time rate | Orders with delivery date <= estimated date | Delivered orders with a delivery date | Delivered, delivery date present | Share delivered by the promised day |
| K10 | Late rate | 1 - K9 (orders delivered after the estimated date) | Same as K9 | Same as K9 | Share delivered late |
| K11 | Average delay | Sum of days past estimate | Late orders | Late orders only | How late late orders are, in whole days |
| K12 | Cancellation rate | Orders with status canceled | All orders (every status) | By seller: orders containing the seller's items; orders without items cannot be attributed to a seller | Share cancelled before delivery; `unavailable` is not counted |
| K13 | Avg review score | Sum of review_score | Reviewed orders | One review per order: latest by answer timestamp, ties by review_id | 1 to 5 satisfaction mean |
| K14 | Low-score share | Reviewed orders scoring 1 or 2 | Reviewed orders | As K13 | Share of unhappy customers |
| K15 | Repeat purchase rate | Unique customers with 2+ delivered orders | Unique customers with 1+ delivered orders | Delivered | Share of buyers who came back |
| K16 | RFM segment | Customers per segment | none | Delivered customers; R and M quintiles via NTILE(5), F = 1 / 2 / 3+ | See segment table below |
| K17 | Regional satisfaction | K13 | Reviewed orders | By customer state, with review count | Compare states by score only where the review count is large |

## K16 segment rules

Recency: days from each customer's last delivered purchase to the reference date; R = NTILE(5) of last purchase date ascending, so 5 is most recent. Monetary: sum of item price over delivered orders; M = NTILE(5) ascending. Frequency F: 1, 2, 3+. Reference date: day after the latest delivered purchase. Ties inside NTILE broken by customer_unique_id. Evidence for the buckets: 97.0% of customers bought once (`p1_rfm_frequency.csv`).

| Segment | Rule |
|---|---|
| Champions | F >= 2 and R >= 4 |
| Repeat Lapsing | F >= 2 and R <= 3 |
| Recent High-Value | F = 1, R >= 4, M >= 4 |
| New Customers | F = 1, R >= 4, M <= 3 |
| At-Risk High-Value | F = 1, R <= 3, M >= 4 |
| Hibernating | F = 1, R <= 3, M <= 3 |

## Attribution rules for slices

| Slice | Rule |
|---|---|
| Category (K5, C5) | Item-level for revenue; for review scores an order counts once per distinct category in it |
| Seller (K7, K10-K12) | Revenue item-level; late and cancelled counts use distinct (order, seller) pairs |
| Month | Purchase month of the order |
