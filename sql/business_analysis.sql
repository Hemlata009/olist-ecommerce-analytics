-- business_analysis.sql: analytical queries beyond the reconciled KPI set (PostgreSQL, database olist).
-- Every block starts with "-- name:" and carries a business-question header.
-- scripts/run_business_sql.py runs each block read-only and saves reports/results/sql_<name>.csv.

-- name: monthly_revenue_trend
-- Area: A1
-- Business question: How is revenue growing, with a running total and a smoothed 3-month view?
-- Techniques: CTE, window functions (running SUM, moving AVG), date function
WITH m AS (
  SELECT DATE_TRUNC('month', o.purchase_ts)::date AS month, SUM(i.price) AS revenue, COUNT(DISTINCT o.order_id) AS orders
  FROM fact_orders o JOIN fact_order_items i ON i.order_id = o.order_id
  WHERE o.order_status = 'delivered' GROUP BY 1
)
SELECT month, revenue, orders,
       SUM(revenue) OVER (ORDER BY month) AS running_revenue,
       ROUND(AVG(revenue) OVER (ORDER BY month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS revenue_3m_avg
FROM m ORDER BY month;

-- name: top3_categories_per_state
-- Area: A3/A4
-- Business question: Which three categories lead revenue in each customer state?
-- Techniques: CTE, window function RANK with PARTITION BY, join
WITH x AS (
  SELECT c.customer_state AS state, p.product_category_english AS category, SUM(i.price) AS revenue
  FROM fact_order_items i
  JOIN fact_orders o ON o.order_id = i.order_id AND o.order_status = 'delivered'
  JOIN dim_customer c ON c.customer_id = o.customer_id
  JOIN dim_product p ON p.product_id = i.product_id
  GROUP BY 1, 2
), r AS (
  SELECT *, RANK() OVER (PARTITION BY state ORDER BY revenue DESC) AS rnk FROM x
)
SELECT state, rnk, category, revenue FROM r WHERE rnk <= 3 ORDER BY state, rnk;

-- name: sellers_for_80pct_revenue
-- Area: A5
-- Business question: How many sellers generate 80% of revenue (Pareto check)?
-- Techniques: CTE, window function cumulative SUM, scalar subquery
WITH s AS (
  SELECT i.seller_id, SUM(i.price) AS revenue
  FROM fact_order_items i JOIN fact_orders o ON o.order_id = i.order_id AND o.order_status = 'delivered'
  GROUP BY i.seller_id
), c AS (
  SELECT seller_id, revenue, SUM(revenue) OVER (ORDER BY revenue DESC, seller_id) / SUM(revenue) OVER () AS cum_share,
         ROW_NUMBER() OVER (ORDER BY revenue DESC, seller_id) AS n
  FROM s
)
SELECT (SELECT MIN(n) FROM c WHERE cum_share >= 0.8) AS sellers_for_80pct,
       (SELECT COUNT(*) FROM c) AS active_sellers,
       ROUND((SELECT MIN(n) FROM c WHERE cum_share >= 0.8)::numeric / (SELECT COUNT(*) FROM c), 4) AS share_of_sellers;

-- name: delay_bucket_vs_review
-- Area: C2
-- Business question: How does review score change with how late (or early) an order arrived? (association only)
-- Techniques: CASE, join, aggregate
SELECT CASE WHEN o.days_vs_estimate <= -10 THEN '1: 10+ days early'
             WHEN o.days_vs_estimate < 0 THEN '2: 1-9 days early'
             WHEN o.days_vs_estimate = 0 THEN '3: on the day'
             WHEN o.days_vs_estimate <= 3 THEN '4: 1-3 days late'
             WHEN o.days_vs_estimate <= 7 THEN '5: 4-7 days late'
             ELSE '6: 8+ days late' END AS delay_bucket,
       COUNT(*) AS reviewed_orders, ROUND(AVG(r.review_score), 3) AS avg_score,
       ROUND(100.0 * COUNT(*) FILTER (WHERE r.review_score <= 2) / COUNT(*), 2) AS low_score_pct
FROM fact_orders o JOIN fact_reviews r ON r.order_id = o.order_id
WHERE o.order_status = 'delivered' AND o.days_vs_estimate IS NOT NULL
GROUP BY 1 ORDER BY 1;

-- name: state_scorecard
-- Area: A4/B1/B2/C5
-- Business question: How does each customer state compare on revenue, delivery speed, lateness and satisfaction at once?
-- Techniques: CTEs, multiple joins
WITH rev AS (
  SELECT c.customer_state AS state, SUM(i.price) AS revenue, COUNT(DISTINCT o.order_id) AS orders
  FROM fact_orders o JOIN fact_order_items i ON i.order_id = o.order_id JOIN dim_customer c ON c.customer_id = o.customer_id
  WHERE o.order_status = 'delivered' GROUP BY 1
), dlv AS (
  SELECT c.customer_state AS state, AVG(o.delivery_days) AS avg_days, AVG((o.days_vs_estimate > 0)::int) AS late_rate
  FROM fact_orders o JOIN dim_customer c ON c.customer_id = o.customer_id
  WHERE o.delivery_days IS NOT NULL GROUP BY 1
), sat AS (
  SELECT c.customer_state AS state, AVG(r.review_score) AS avg_score, COUNT(*) AS reviews
  FROM fact_reviews r JOIN fact_orders o ON o.order_id = r.order_id JOIN dim_customer c ON c.customer_id = o.customer_id GROUP BY 1
)
SELECT rev.state, rev.orders, ROUND(rev.revenue, 2) AS revenue, ROUND(dlv.avg_days::numeric, 2) AS avg_delivery_days,
       ROUND(100 * dlv.late_rate::numeric, 2) AS late_pct, ROUND(sat.avg_score::numeric, 3) AS avg_score, sat.reviews
FROM rev JOIN dlv USING (state) JOIN sat USING (state) ORDER BY rev.revenue DESC;

-- name: seller_risk_scorecard
-- Area: B3/B4/C1
-- Business question: Which sellers with meaningful volume combine high lateness, cancellations and poor reviews?
-- Techniques: CTE, subquery, HAVING, join
WITH pairs AS (SELECT DISTINCT order_id, seller_id FROM fact_order_items),
x AS (
  SELECT p.seller_id, COUNT(*) AS orders,
         COUNT(*) FILTER (WHERE o.order_status = 'canceled') AS canceled,
         COUNT(*) FILTER (WHERE o.days_vs_estimate > 0) AS late,
         COUNT(*) FILTER (WHERE o.days_vs_estimate IS NOT NULL) AS timed,
         AVG(r.review_score) AS avg_score
  FROM pairs p JOIN fact_orders o ON o.order_id = p.order_id LEFT JOIN fact_reviews r ON r.order_id = o.order_id
  GROUP BY p.seller_id HAVING COUNT(*) >= 100
)
SELECT x.seller_id, s.seller_state, x.orders,
       ROUND(100.0 * x.late / NULLIF(x.timed, 0), 2) AS late_pct,
       ROUND(100.0 * x.canceled / x.orders, 2) AS cancel_pct,
       ROUND(x.avg_score::numeric, 3) AS avg_score
FROM x JOIN dim_seller s USING (seller_id)
WHERE x.avg_score < (SELECT AVG(review_score) FROM fact_reviews)
ORDER BY late_pct DESC NULLS LAST LIMIT 20;

-- name: first_order_cohort_repeat
-- Area: C3
-- Business question: Which monthly acquisition cohorts come back for a second purchase?
-- Techniques: CTE, window functions (MIN OVER, ROW_NUMBER), date function
WITH d AS (
  SELECT cu.customer_unique_id, o.order_id, o.purchase_ts,
         ROW_NUMBER() OVER (PARTITION BY cu.customer_unique_id ORDER BY o.purchase_ts, o.order_id) AS nth
  FROM fact_orders o JOIN dim_customer cu ON cu.customer_id = o.customer_id WHERE o.order_status = 'delivered'
), f AS (
  SELECT customer_unique_id, TO_CHAR(MIN(purchase_ts) FILTER (WHERE nth = 1), 'YYYY-MM') AS cohort, MAX(nth) AS orders
  FROM d GROUP BY customer_unique_id
)
SELECT cohort, COUNT(*) AS customers, COUNT(*) FILTER (WHERE orders >= 2) AS repeaters,
       ROUND(100.0 * COUNT(*) FILTER (WHERE orders >= 2) / COUNT(*), 2) AS repeat_pct
FROM f WHERE cohort BETWEEN '2017-01' AND '2018-08' GROUP BY cohort ORDER BY cohort;

-- name: days_between_first_and_second_order
-- Area: C3
-- Business question: How long do repeat customers wait before buying again?
-- Techniques: CTE, window function LEAD, ordered-set aggregate, date subtraction
WITH d AS (
  SELECT cu.customer_unique_id, o.purchase_ts,
         ROW_NUMBER() OVER (PARTITION BY cu.customer_unique_id ORDER BY o.purchase_ts, o.order_id) AS nth,
         LEAD(o.purchase_ts) OVER (PARTITION BY cu.customer_unique_id ORDER BY o.purchase_ts, o.order_id) AS next_ts
  FROM fact_orders o JOIN dim_customer cu ON cu.customer_id = o.customer_id WHERE o.order_status = 'delivered'
)
SELECT COUNT(*) AS repeat_customers,
       ROUND(AVG(EXTRACT(EPOCH FROM (next_ts - purchase_ts)) / 86400)::numeric, 1) AS avg_days_to_second,
       ROUND((PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY EXTRACT(EPOCH FROM (next_ts - purchase_ts)) / 86400))::numeric, 1) AS median_days_to_second,
       COUNT(*) FILTER (WHERE next_ts::date = purchase_ts::date) AS same_day_second_orders
FROM d WHERE nth = 1 AND next_ts IS NOT NULL;

-- name: payment_mix
-- Area: R2
-- Business question: How is payment value split by payment type, and how many instalments are used?
-- Techniques: join, window function SUM OVER, aggregate
SELECT payment_type, COUNT(*) AS payment_rows, ROUND(SUM(payment_value), 2) AS payment_value,
       ROUND(100 * SUM(payment_value) / SUM(SUM(payment_value)) OVER (), 2) AS value_pct,
       ROUND(AVG(payment_installments), 2) AS avg_installments
FROM fact_payments GROUP BY payment_type ORDER BY payment_value DESC;

-- name: payment_vs_price_variance
-- Area: R2
-- Business question: How far do payment totals drift from item price plus freight?
-- Techniques: CASE, aggregate
SELECT CASE WHEN payment_total IS NULL THEN 'no payment'
             WHEN ABS(payment_variance) <= 0.01 THEN 'matches price+freight'
             WHEN payment_variance > 0 THEN 'paid more than price+freight'
             ELSE 'paid less than price+freight' END AS variance_class,
       COUNT(*) AS orders, ROUND(SUM(COALESCE(payment_variance, 0)), 2) AS total_variance
FROM fact_orders WHERE item_count > 0 GROUP BY 1 ORDER BY orders DESC;

-- name: orders_by_weekday
-- Area: A1
-- Business question: On which weekdays do customers buy?
-- Techniques: join to dim_date, window function
SELECT d.day_of_week, d.day_name, COUNT(*) AS orders,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct
FROM fact_orders o JOIN dim_date d ON d.date_key = o.purchase_date_key
WHERE o.order_status = 'delivered' GROUP BY 1, 2 ORDER BY 1;

-- name: freight_share_by_state
-- Area: A4
-- Business question: How heavy is freight relative to product price by customer state?
-- Techniques: join, aggregate
SELECT c.customer_state AS state, ROUND(SUM(o.freight_total), 2) AS freight, ROUND(SUM(o.items_price), 2) AS price,
       ROUND(100 * SUM(o.freight_total) / SUM(o.items_price), 2) AS freight_pct_of_price
FROM fact_orders o JOIN dim_customer c ON c.customer_id = o.customer_id
WHERE o.order_status = 'delivered' AND o.item_count > 0 GROUP BY 1 ORDER BY freight_pct_of_price DESC;

-- name: lowest_scoring_categories
-- Area: C5
-- Business question: Which categories with at least 200 reviews have the worst scores?
-- Techniques: CTE, HAVING, subquery
WITH oc AS (
  SELECT DISTINCT i.order_id, p.product_category_english AS category
  FROM fact_order_items i JOIN dim_product p ON p.product_id = i.product_id
)
SELECT oc.category, COUNT(*) AS reviews, ROUND(AVG(r.review_score), 3) AS avg_score,
       ROUND(100.0 * COUNT(*) FILTER (WHERE r.review_score <= 2) / COUNT(*), 2) AS low_score_pct
FROM oc JOIN fact_reviews r ON r.order_id = oc.order_id
GROUP BY oc.category HAVING COUNT(*) >= 200 ORDER BY avg_score LIMIT 10;

-- name: new_vs_repeat_by_month
-- Area: C3
-- Business question: How many customers each month are first-time buyers versus returning ones?
-- Techniques: CTE, window function MIN OVER, CASE, date function
WITH d AS (
  SELECT cu.customer_unique_id, o.order_id, DATE_TRUNC('month', o.purchase_ts)::date AS month,
         MIN(DATE_TRUNC('month', o.purchase_ts)::date) OVER (PARTITION BY cu.customer_unique_id) AS first_month,
         ROW_NUMBER() OVER (PARTITION BY cu.customer_unique_id ORDER BY o.purchase_ts, o.order_id) AS nth
  FROM fact_orders o JOIN dim_customer cu ON cu.customer_id = o.customer_id WHERE o.order_status = 'delivered'
)
SELECT TO_CHAR(month, 'YYYY-MM') AS year_month,
       COUNT(*) FILTER (WHERE nth = 1) AS new_customer_orders,
       COUNT(*) FILTER (WHERE nth > 1) AS repeat_customer_orders
FROM d GROUP BY month ORDER BY month;

-- name: cancellations_by_stage
-- Area: B3
-- Business question: At which stage are cancelled orders lost, and what do they cost?
-- Techniques: CASE, aggregate
SELECT CASE WHEN approved_ts IS NULL THEN 'never approved'
             WHEN carrier_ts IS NULL THEN 'approved, not handed to carrier'
             ELSE 'handed to carrier' END AS stage,
       COUNT(*) AS canceled_orders, ROUND(SUM(items_price), 2) AS lost_item_value
FROM fact_orders WHERE order_status = 'canceled' GROUP BY 1 ORDER BY canceled_orders DESC;

-- name: estimate_vs_actual_lead_time
-- Area: B1/B2
-- Business question: Are delivery promises padded or tight, by customer state?
-- Techniques: join, date arithmetic
SELECT c.customer_state AS state, COUNT(*) AS orders,
       ROUND(AVG((o.estimated_delivery_ts::date - o.purchase_ts::date))::numeric, 1) AS avg_promised_days,
       ROUND(AVG(o.delivery_days)::numeric, 1) AS avg_actual_days,
       ROUND(AVG(o.estimated_delivery_ts::date - o.delivered_customer_ts::date)::numeric, 1) AS avg_days_early
FROM fact_orders o JOIN dim_customer c ON c.customer_id = o.customer_id
WHERE o.delivery_days IS NOT NULL GROUP BY 1 ORDER BY avg_days_early;

-- name: late_review_score_distribution
-- Area: C2
-- Business question: What do the score distributions look like for late versus on-time orders?
-- Techniques: CASE, join, window function
SELECT CASE WHEN o.is_late THEN 'late' ELSE 'on_time' END AS outcome, r.review_score, COUNT(*) AS reviews,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY o.is_late), 2) AS pct_within_outcome
FROM fact_orders o JOIN fact_reviews r ON r.order_id = o.order_id
WHERE o.is_late IS NOT NULL GROUP BY o.is_late, r.review_score ORDER BY 1, 2;
