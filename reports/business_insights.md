# Business insights

Marketplace operations and customer experience on the Olist dataset (purchases from 2016-09 to 2018-10). All numbers are produced by code that ran (notebooks and SQL) and are saved under reports/results/; the Source line of each finding names the files. Statistical findings are associations only. KPI definitions: docs/kpi_definitions.md. The Python, SQL and DAX replica agree on every KPI (82 compared columns, 0 differences).

## 1. Growth is real but flattened in 2018

- **What the data shows:** Delivered revenue is R$ 13.22 M over 96,478 orders (AOV R$ 137.04). January to August 2018 revenue is 141% above the same months of 2017, but the median month-over-month growth in 2018 is only 0.9% against 6.7% for the full complete-month window. The peak month is 2017-11 at R$ 0.99 M.
- **Supporting KPI:** K1, K2, K3, K4 (K4 only for complete months, see docs/kpi_definitions.md). AOV stayed between R$ 124.38 and R$ 149.06, so growth came from order count rather than basket size.
- **Why it matters:** the early-2017 ramp-up inflates the headline growth; the current run rate is close to flat.
- **Action:** treat 2018 as a plateau when planning; set acquisition and retention targets from the 2018 run rate, not the 2017 ramp. The data does not explain the 2017-11 peak, so do not attribute it to a campaign without checking marketing records.
- **Metric to monitor:** K4 monthly MoM growth and K2 monthly orders.
- **Source:** reports/results/eda_monthly_revenue_orders_aov.csv, eda_mom_growth.csv, eda_summary.json.

## 2. Late delivery is strongly associated with unhappy customers

- **What the data shows:** delivered orders that arrived after the estimated date average a review score of 2.27 against 4.29 for on-time orders (n = 6,381 late, 89,443 on time; bootstrap interval for the gap 1.98 to 2.06). Orders 8 or more days late have an average score of 1.70 and 79.3% of them score 1 or 2, versus 8.9% for orders 10 or more days early.
- **Statistics:** Spearman rho between days versus estimate and score is -0.176 and between delivery days and score -0.235 (p below 1e-300 for both, n = 95,824). Mann-Whitney late vs on-time has a rank-biserial effect of -0.638; the probability that a random late order scores higher than a random on-time order is 18.1%.
- **Caveat:** this is association, not causation. Late orders also differ by region, seller and category, and a review may reflect the product rather than the courier.
- **Supporting KPI:** K10, K11, K13 (C2).
- **Why it matters:** only 6.8% of timed deliveries are late (6.7% of reviewed timed deliveries) yet they account for 32.5% of the 1 and 2 star reviews among those orders (association), so late delivery is a concentrated and visible place to look for satisfaction gains.
- **Action:** target the long-late tail first (late orders average 10.6 days late, 21% of late orders are 15 or more days late), and proactively message customers whose order will miss the estimate.
- **Metric to monitor:** K10 late rate and K13 average score split by on-time and late (Power BI page 3).
- **Source:** reports/results/eda_c2_delay_vs_score.json, sql_delay_bucket_vs_review.csv, eda_delay_buckets.csv.

## 3. Lateness and slow delivery are regional problems

- **What the data shows:** the late rate is 21.4% in AL, 17.4% in MA and 15.2% in SE (the three worst states with 300 or more timed orders), against 4.5% in SP. Average delivery time is 8.8 days in SP and 29.4 days in RR (the slowest state, with few orders: see eda_delivery_days_by_state.csv). Freight is heaviest in the same state: RR pays 28.1% of the product price in freight.
- **Estimates are padded on average but not where it counts:** on-time orders arrive 13.5 days early on average, and in AL the promise is 33.2 days against 24.5 actual, yet 21.4% of orders there still miss it. The spread, not the average, is the problem.
- **Supporting KPI:** K8, K9, K10, K11 by customer state (B1, B4).
- **Why it matters:** promising more days does not fix late orders when the variance is the issue, and long estimates may cost conversion (not measurable here).
- **Action:** set estimates per state from the delivery-time distribution (a percentile, not the mean), and open a carrier review for the worst states.
- **Metric to monitor:** K10 by state weekly; the gap between promised and actual days.
- **Source:** reports/results/eda_late_by_state.csv, eda_delivery_days_by_state.csv, sql_estimate_vs_actual_lead_time.csv, sql_freight_share_by_state.csv.

## 4. Demand is concentrated in three states and ten categories; sellers are not

- **What the data shows:** SP alone is 38.3% of revenue and SP, RJ and MG together are 63.4%. The top 10 of 74 categories hold 62.4% of revenue, led by health_beauty at 9.3%. Sellers are far less concentrated: the top 10 sellers hold 13.3% and it takes 533 of 2,970 sellers (17.9%) to reach 80% of revenue.
- **Supporting KPI:** K5, K6, K7 (A3, A4, A5).
- **Why it matters:** the marketplace does not depend on any single seller (the largest is 1.7% of revenue), but it depends on one region for demand; any logistics problem in the south-east hits most revenue.
- **Action:** protect SP, RJ and MG service levels first; treat growth in other states as an acquisition and logistics project, using finding 3.
- **Metric to monitor:** K6 share of the top 3 states; K7 top-10 share.
- **Source:** reports/results/eda_state_share.csv, eda_category_share.csv, eda_seller_top50.csv, sql_sellers_for_80pct_revenue.csv.

## 5. Almost nobody comes back, and the biggest segment by revenue has not returned

- **What the data shows:** the repeat purchase rate is 3.0% (2,801 of 93,358 customers). Repeat customers wait 81.2 days on average (median 29.0) for the second order, and 829 of those second orders are placed the same day, which looks like basket splitting rather than loyalty. Customers whose first order was late repeat at 2.52% against 3.04% after an on-time first order (descriptive; the difference is small and not tested).
- **RFM view (K16):** At-Risk High-Value customers (single purchase, older, high spend) number 20,725 and hold 42.0% of revenue; Recent High-Value hold 29.3%. Champions are only 1,203 customers and 2.5% of revenue.
- **Supporting KPI:** K15, K16 (C3, C4).
- **Why it matters:** revenue depends on continuous new-customer acquisition; a small lift in repeat rate is large relative to the 3.0% base.
- **Action:** run a second-purchase campaign aimed at the At-Risk High-Value and Recent High-Value segments, and test it against a holdout group so the effect can be measured.
- **Metric to monitor:** K15 repeat rate; the size of the At-Risk High-Value segment; days to second order.
- **Source:** reports/results/eda_repeat_rate.csv, eda_rfm_segments.csv, eda_repeat_by_first_order_outcome.csv, sql_days_between_first_and_second_order.csv, sql_first_order_cohort_repeat.csv.

## 6. Cancellations are rare; unavailable orders are as large as cancellations

- **What the data shows:** the cancellation rate is 0.63% (625 of 99,441 orders), and a further 609 orders have status unavailable, which is not counted as cancelled (decision on order statuses). Of cancelled orders, 409 were approved but never reached the carrier. Among 429 sellers with 50 or more orders the highest seller cancellation rate is 5.7%.
- **Supporting KPI:** K12 (B3).
- **Why it matters:** the rate is low enough that it is not a priority on its own, but the stage split points to stock or fulfilment failures after approval.
- **Action:** review the sellers at the top of the cancellation list and track unavailable alongside cancelled as one stock-failure metric.
- **Metric to monitor:** K12 plus the unavailable count, by seller (Power BI page 2).
- **Source:** reports/results/eda_cancel_by_seller_top15_min50orders.csv, eda_cancel_by_state.csv, sql_cancellations_by_stage.csv, p1_order_statuses.csv.

## 7. Satisfaction gaps follow the late-delivery map

- **What the data shows:** the average review score is 4.09 and 14.7% of reviewed orders score 1 or 2 (K13, K14). Across the 27 states, state late rate and state average score have a Spearman correlation of -0.85. Among states with 500 or more reviews the lowest is MA at 3.76; the lowest category with 200 or more reviews is office_furniture at 3.62 (1,263 reviews).
- **Caveat:** a correlation across 27 states is an ecological association; it does not show that lateness causes the state gaps. RR has the lowest score (3.61) but only 46 reviews.
- **Supporting KPI:** K13, K14, K17 (C5).
- **Why it matters:** category and state scores identify where product and logistics fixes pay off first.
- **Action:** review office_furniture listings (product quality or delivery of bulky goods) and pair state-level service fixes with finding 3.
- **Metric to monitor:** K17 by state with review counts, K13 by category.
- **Source:** reports/results/eda_score_by_state.csv, eda_lowest_scoring_categories_min200.csv, eda_summary.json.

## 8. Revenue is item price; payments are higher and not a revenue measure

- **What the data shows:** for orders with items, total payments are R$ 15.85 M against R$ 13.59 M of item price (the gap is mostly freight, which is excluded from K1). After adding freight, 98,362 orders match within one centavo and 303 do not. Credit card is 78.3% of payment value and averages 3.51 instalments; boleto is 17.9%.
- **Supporting KPI:** K1 definition (R2).
- **Why it matters:** revenue computed from payments would overstate K1 and double count orders with several payment rows; the data quality report shows the same join inflates revenue when payments are not aggregated first.
- **Action:** keep K1 on item price in every tool and reconcile it monthly against finance if payment totals are used elsewhere.
- **Metric to monitor:** payment variance count (data checks in the Excel workbook).
- **Source:** reports/results/p1_payment_vs_price.csv, sql_payment_vs_price_variance.csv, sql_payment_mix.csv, p2_revenue_join_checks.csv.
