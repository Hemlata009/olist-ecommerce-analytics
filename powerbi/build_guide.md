# Build guide: 3 dashboards plus a check page

**The report is now generated (2026-12-01):** `scripts/make_pbip.py` builds all pages below into `powerbi/OlistAnalytics.pbip`; open it in Power BI Desktop and click Refresh. This guide stays as the design specification. Differences from the original wireframes, all to keep numbers testable and the canvas readable: slicers sit in the page header (month range on `dim_date[month_start]`, state dropdown), synced across pages; Top N / Bottom N / 50+ order limits are measures (`K1 Revenue Top 10 Category`, `K17 Lowest Score Category`, `Seller ... 50+`) instead of visual filters; monthly trend visuals use the `... Trend` measures, which are blank for incomplete months (same rule as K4); revenue by state is a bar chart (no map service needed); the box plot (marketplace visual) is replaced by average days vs estimate per review score; the order status donut is dropped (97% of orders are delivered, so it showed one bar; the cancellation-rate card carries the signal) and the seller scorecard takes its space.

Canvas 1280 x 720 (16:9). Import `theme_light.json`, then build a dark variant by importing `theme_dark.json` (View > Themes > Browse for themes). Colours come from the theme in fixed order, so assign them by series order, never by hand. Measures are in `dax_measures.dax`; the model is in `model_and_relationships.md`.

## Visual rules (all pages)

| Rule | How |
|---|---|
| One axis per chart | No dual-axis or combo charts; revenue and orders are two visuals |
| Fixed categorical colours | Theme data colours 1 to 8 in order; never more than 8 series |
| Status colours reserved | Green (good) and red (bad) only for on-time / late, always with a text label; never for categories |
| Legends | On every multi-series chart; off on single-series charts |
| Light and dark | Same layout under both theme files; check contrast of data labels |
| Titles | State the measure and the filter, e.g. "Monthly revenue (BRL, delivered orders)" |
| Slicers (pages 1 to 3) | dim_date[year_month] (range) and dim_customer[customer_state], synced across pages. No category slicer: dim_product only filters fact_order_items, so under it K1 would shrink while K2 and K3 stay at all delivered orders (wrong K3) and K8 to K15 would ignore it. Category analysis uses the category bar visuals (page 1 visual 4, page 3 visual 9), which use item-grain or TREATAS measures. |

K4 and all rate measures only make sense at the grain shown; leave K4 on month axes. Format: revenue "R$ #,0", rates 0.0%, days 0.0.

## Slicer scope

| Visual group | Date slicer | State slicer | Note |
|---|---|---|---|
| Everything built on fact_orders, fact_order_items, fact_reviews | Applies | Applies | Filters flow dim_date and dim_customer to orders, then to items and reviews |
| Seller grain visuals (Seller measures) | Applies | Applies | Seller order ids are pushed back onto fact_orders with TREATAS |
| RFM visuals (rfm_customer: page 3 visuals 5 and 6) | Ignored | Ignored | rfm_customer is the one side to dim_customer, so filters do not flow up to it; use Edit Interactions to switch both slicers off for these two visuals and say so in their titles |
| New vs repeat by month (helper table) | Ignored | Ignored | Static table from the SQL result |

## Page 1: Executive Overview

| # | Visual | Position (x, y, w, h) | Fields |
|---|---|---|---|
| 1 | Card x6 | y 20, h 90, w 190 each, x from 20 | K1 Revenue, K2 Orders, K3 AOV, K4 MoM Growth (latest complete month: filter year_month = 2018-08), K13 Avg Review Score, K9 On-Time Rate |
| 2 | Line chart: monthly revenue | 20, 130, 620, 260 | Axis dim_date[year_month]; value K1 Revenue |
| 3 | Column chart: monthly orders | 660, 130, 600, 260 | Axis year_month; value K2 Orders |
| 4 | Bar chart: top 10 categories | 20, 410, 420, 290 | Axis product_category_english (Top N 10 by K1 Revenue); value K1 Revenue; tooltip K5 Category Share |
| 5 | Filled map or bar: revenue by state | 460, 410, 380, 290 | dim_customer[customer_state]; value K1 Revenue; tooltip K6 Region Share |
| 6 | Line chart: seller concentration curve | 860, 410, 400, 290 | X dim_seller[Revenue Rank]; value K7 Cumulative Share; card above it: K7 Top10 Share |

## Page 2: Operations and Delivery

| # | Visual | Position | Fields |
|---|---|---|---|
| 1 | Card x6 | y 20, h 90 | K8 Avg Delivery Days, K9 On-Time Rate, K10 Late Rate, K11 Avg Delay Days, K12 Cancellation Rate, K2 Orders |
| 2 | Line chart: on-time by month | 20, 130, 620, 250 | Axis year_month; value K9 On-Time Rate (single line, label on-time) |
| 3 | Histogram: delivery time | 660, 130, 600, 250 | Create bins on fact_orders[delivery_days] (size 2 days, cap at 60 via a filter); value Count of order_id |
| 4 | Bar chart: late rate by state | 20, 400, 420, 300 | customer_state; value K10 Late Rate; bars in the bad colour, titled "Late share" |
| 5 | Table: sellers with most late orders | 460, 400, 420, 300 | seller_id; Seller Late Orders (sorted desc), Seller Timed Orders, Seller Late Rate; filter Seller Timed Orders >= 50 |
| 6 | Donut or bar: order status mix | 900, 400, 360, 140 | fact_orders[order_status]; value Count of order_id |
| 7 | Table: seller scorecard | 900, 550, 360, 150 | seller_id, seller_state, Seller Orders, Seller Cancellation Rate, Seller Avg Delay Days |

## Page 3: Customer Experience

| # | Visual | Position | Fields |
|---|---|---|---|
| 1 | Card x6 | y 20, h 90 | K13 Avg Review Score, K14 Low-Score Share, K15 Repeat Rate, K13 Reviews, K15 Customers 1+, K15 Customers 2+ |
| 2 | Column chart: score distribution | 20, 130, 300, 240 | fact_reviews[review_score]; value K14 Score Share |
| 3 | Column chart: score by delivery outcome | 340, 130, 300, 240 | Two measures K13 Avg Score On-Time (good colour) and K13 Avg Score Late (bad colour), each labelled |
| 4 | Bar chart: score by state | 660, 130, 300, 240 | customer_state; K13 Avg Review Score; axis min 3; tooltip K13 Reviews |
| 5 | Bar chart: RFM segment sizes | 980, 130, 280, 240 | rfm_customer[segment]; K16 Segment Customers |
| 6 | Matrix heatmap: recency vs frequency | 20, 390, 300, 310 | Rows r_score (5 at top), columns f_bucket; values K16 Segment Customers; conditional colour scale |
| 7 | Stacked column: new vs repeat by month | 340, 390, 300, 310 | Needs a customer-order sequence; use the SQL result `reports/results/sql_new_vs_repeat_by_month.csv` as an extra table (see note) |
| 8 | Box plot: delay vs score | 660, 390, 300, 310 | Marketplace visual "Box and Whisker"; category review_score; values fact_orders[days_vs_estimate] (association only, say so in the title) |
| 9 | Bar chart: lowest-scoring categories | 980, 390, 280, 310 | product_category_english; K17 Category Avg Score; filter K17 Category Reviews >= 200; Bottom N 10 |

Note on visual 7: new-vs-repeat needs each order's sequence number per person, which is not a column in the star schema. Load `reports/results/sql_new_vs_repeat_by_month.csv` as a small helper table (columns year_month, new_customer_orders, repeat_customer_orders) and chart its two columns as a stacked column with a legend.

## Check page (Page 4, hidden before publishing)

Build a table visual per row group of `check_page_expected_values.csv`: import the CSV as table `check_expected`; add a card or table showing each named measure under its filter context beside the `expected_value`. Every row must match to the displayed precision (counts exact, money to 0.01, rates to 6 decimals). A mismatch means the DAX was mistyped or a relationship differs from `model_and_relationships.md`.

## Owner steps

1. Load the CSVs, create relationships, mark `dim_date` as the date table.
2. Paste measures and the two calculated columns from `dax_measures.dax`.
3. Build pages 1 to 3 and the check page; compare the check page with the expected values.
4. Save as .pbix outside the repository (`*.pbix` is gitignored).
