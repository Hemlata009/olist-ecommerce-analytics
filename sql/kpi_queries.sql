-- kpi_queries.sql: one query per reconciled KPI view (PostgreSQL, database olist).
-- Every block starts with "-- name:" and carries a business-question header.
-- scripts/reconcile.py runs each block read-only and compares it with Python and the DAX replica.

-- name: k1_total
-- KPI: K1 Revenue (A1)
-- Business question: What is total product revenue from delivered orders?
-- Techniques: join, aggregate
SELECT SUM(i.price) AS revenue
FROM fact_order_items i
JOIN fact_orders o ON o.order_id = i.order_id
WHERE o.order_status = 'delivered';

-- name: k1_monthly
-- KPI: K1 Revenue by month (A1)
-- Business question: How does monthly delivered revenue trend over time?
-- Techniques: join, date function
SELECT TO_CHAR(o.purchase_ts, 'YYYY-MM') AS year_month, SUM(i.price) AS revenue
FROM fact_order_items i
JOIN fact_orders o ON o.order_id = i.order_id
WHERE o.order_status = 'delivered'
GROUP BY 1;

-- name: k2_total
-- KPI: K2 Orders (A1)
-- Business question: How many orders were delivered?
-- Techniques: aggregate
SELECT COUNT(DISTINCT order_id) AS orders FROM fact_orders WHERE order_status = 'delivered';

-- name: k2_monthly
-- KPI: K2 Orders by month (A1)
-- Business question: How many orders are delivered each month?
-- Techniques: date function
SELECT TO_CHAR(purchase_ts, 'YYYY-MM') AS year_month, COUNT(DISTINCT order_id) AS orders
FROM fact_orders WHERE order_status = 'delivered' GROUP BY 1;

-- name: k3_total
-- KPI: K3 Average order value (A1)
-- Business question: What is the average product value of a delivered order?
-- Techniques: CTE, subquery
WITH r AS (
  SELECT SUM(i.price) AS revenue FROM fact_order_items i JOIN fact_orders o ON o.order_id = i.order_id WHERE o.order_status = 'delivered'
), n AS (SELECT COUNT(*) AS orders FROM fact_orders WHERE order_status = 'delivered')
SELECT (r.revenue / n.orders)::float8 AS aov FROM r, n;

-- name: k3_monthly
-- KPI: K3 Average order value by month (A1)
-- Business question: How does basket value change month to month?
-- Techniques: CTE, join, date function
WITH r AS (
  SELECT TO_CHAR(o.purchase_ts, 'YYYY-MM') AS year_month, SUM(i.price) AS revenue
  FROM fact_order_items i JOIN fact_orders o ON o.order_id = i.order_id WHERE o.order_status = 'delivered' GROUP BY 1
), n AS (
  SELECT TO_CHAR(purchase_ts, 'YYYY-MM') AS year_month, COUNT(*) AS orders FROM fact_orders WHERE order_status = 'delivered' GROUP BY 1
)
SELECT r.year_month, (r.revenue / n.orders)::float8 AS aov FROM r JOIN n USING (year_month);

-- name: k4_monthly
-- KPI: K4 Month-over-month growth (A2)
-- Business question: By what percentage did revenue grow versus the prior month, in complete months only?
-- Techniques: CTE, window function LAG, join to dim_date
WITH m AS (
  SELECT d.year_month, SUM(i.price) AS revenue
  FROM fact_order_items i
  JOIN fact_orders o ON o.order_id = i.order_id
  JOIN dim_date d ON d.date_key = o.purchase_date_key
  WHERE o.order_status = 'delivered' AND d.is_complete_month
  GROUP BY d.year_month
), l AS (
  SELECT year_month, revenue, LAG(revenue) OVER (ORDER BY year_month) AS prior_revenue FROM m
)
SELECT year_month, revenue, prior_revenue, ((revenue - prior_revenue) / prior_revenue)::float8 AS mom_growth
FROM l WHERE prior_revenue IS NOT NULL;

-- name: k5_category
-- KPI: K5 Category share (A3)
-- Business question: Which product categories contribute most revenue?
-- Techniques: join, window function SUM OVER
SELECT p.product_category_english AS category, SUM(i.price) AS revenue,
       (SUM(i.price) / SUM(SUM(i.price)) OVER ())::float8 AS share
FROM fact_order_items i
JOIN fact_orders o ON o.order_id = i.order_id
JOIN dim_product p ON p.product_id = i.product_id
WHERE o.order_status = 'delivered'
GROUP BY p.product_category_english;

-- name: k6_state
-- KPI: K6 Region share (A4)
-- Business question: Which customer states contribute most revenue?
-- Techniques: join, window function SUM OVER
SELECT c.customer_state AS state, SUM(i.price) AS revenue,
       (SUM(i.price) / SUM(SUM(i.price)) OVER ())::float8 AS share
FROM fact_order_items i
JOIN fact_orders o ON o.order_id = i.order_id
JOIN dim_customer c ON c.customer_id = o.customer_id
WHERE o.order_status = 'delivered'
GROUP BY c.customer_state;

-- name: k7_seller
-- KPI: K7 Seller concentration (A5)
-- Business question: How concentrated is revenue across sellers, and what is the cumulative curve?
-- Techniques: CTE, window functions ROW_NUMBER and cumulative SUM
WITH s AS (
  SELECT i.seller_id, SUM(i.price) AS revenue
  FROM fact_order_items i JOIN fact_orders o ON o.order_id = i.order_id
  WHERE o.order_status = 'delivered' GROUP BY i.seller_id
), t AS (
  SELECT seller_id, revenue, (revenue / SUM(revenue) OVER ())::float8 AS share,
         ROW_NUMBER() OVER (ORDER BY revenue DESC, seller_id COLLATE "C") AS rank
  FROM s
)
SELECT seller_id, revenue, share, rank,
       SUM(share) OVER (ORDER BY rank) AS cum_share
FROM t;

-- name: k7_top10
-- KPI: K7 Top-10 seller share (A5)
-- Business question: What share of revenue do the ten biggest sellers hold?
-- Techniques: CTE, subquery
WITH s AS (
  SELECT i.seller_id, SUM(i.price) AS revenue
  FROM fact_order_items i JOIN fact_orders o ON o.order_id = i.order_id
  WHERE o.order_status = 'delivered' GROUP BY i.seller_id
)
SELECT ((SELECT SUM(revenue) FROM (SELECT revenue FROM s ORDER BY revenue DESC, seller_id COLLATE "C" LIMIT 10) top10)
        / (SELECT SUM(revenue) FROM s))::float8 AS top10_share;

-- name: k8_total
-- KPI: K8 Delivery time (B1)
-- Business question: How many days does a delivered order take from purchase to the customer?
-- Techniques: aggregate, date arithmetic, ordered-set aggregate
SELECT AVG(EXTRACT(EPOCH FROM (delivered_customer_ts - purchase_ts)) / 86400)::float8 AS avg_days,
       (PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY EXTRACT(EPOCH FROM (delivered_customer_ts - purchase_ts)) / 86400))::float8 AS median_days,
       COUNT(*) AS orders
FROM fact_orders WHERE order_status = 'delivered' AND delivered_customer_ts IS NOT NULL;

-- name: k8_state
-- KPI: K8 Delivery time by state (B1)
-- Business question: Which customer states wait longest for delivery?
-- Techniques: join, date arithmetic
SELECT c.customer_state AS state,
       AVG(EXTRACT(EPOCH FROM (o.delivered_customer_ts - o.purchase_ts)) / 86400)::float8 AS avg_days, COUNT(*) AS orders
FROM fact_orders o JOIN dim_customer c ON c.customer_id = o.customer_id
WHERE o.order_status = 'delivered' AND o.delivered_customer_ts IS NOT NULL
GROUP BY c.customer_state;

-- name: k8_monthly
-- KPI: K8 Delivery time by month (B1)
-- Business question: Is delivery getting slower or faster over time?
-- Techniques: date function
SELECT TO_CHAR(purchase_ts, 'YYYY-MM') AS year_month,
       AVG(EXTRACT(EPOCH FROM (delivered_customer_ts - purchase_ts)) / 86400)::float8 AS avg_days, COUNT(*) AS orders
FROM fact_orders WHERE order_status = 'delivered' AND delivered_customer_ts IS NOT NULL GROUP BY 1;

-- name: k9_total
-- KPI: K9 On-time rate (B2)
-- Business question: What share of timed deliveries arrive on or before the estimated date?
-- Techniques: CASE, date cast
SELECT AVG(CASE WHEN delivered_customer_ts::date <= estimated_delivery_ts::date THEN 1.0 ELSE 0.0 END)::float8 AS ontime_rate, COUNT(*) AS orders
FROM fact_orders WHERE order_status = 'delivered' AND delivered_customer_ts IS NOT NULL;

-- name: k9_state
-- KPI: K9 On-time rate by state (B2)
-- Business question: Which states get on-time delivery least often?
-- Techniques: join, CASE
SELECT c.customer_state AS state,
       AVG(CASE WHEN o.delivered_customer_ts::date <= o.estimated_delivery_ts::date THEN 1.0 ELSE 0.0 END)::float8 AS ontime_rate, COUNT(*) AS orders
FROM fact_orders o JOIN dim_customer c ON c.customer_id = o.customer_id
WHERE o.order_status = 'delivered' AND o.delivered_customer_ts IS NOT NULL GROUP BY c.customer_state;

-- name: k9_monthly
-- KPI: K9 On-time rate by month (B2)
-- Business question: Did on-time performance change over the months?
-- Techniques: CASE, date function
SELECT TO_CHAR(purchase_ts, 'YYYY-MM') AS year_month,
       AVG(CASE WHEN delivered_customer_ts::date <= estimated_delivery_ts::date THEN 1.0 ELSE 0.0 END)::float8 AS ontime_rate, COUNT(*) AS orders
FROM fact_orders WHERE order_status = 'delivered' AND delivered_customer_ts IS NOT NULL GROUP BY 1;

-- name: k10_total
-- KPI: K10 Late rate (B2)
-- Business question: What share of timed deliveries arrive after the estimated date?
-- Techniques: CASE, date cast
SELECT AVG(CASE WHEN delivered_customer_ts::date > estimated_delivery_ts::date THEN 1.0 ELSE 0.0 END)::float8 AS late_rate,
       COUNT(*) FILTER (WHERE delivered_customer_ts::date > estimated_delivery_ts::date) AS late_orders, COUNT(*) AS orders
FROM fact_orders WHERE order_status = 'delivered' AND delivered_customer_ts IS NOT NULL;

-- name: k10_state
-- KPI: K10 Late rate by state (B4)
-- Business question: Which customer states have the most late deliveries?
-- Techniques: join, FILTER
SELECT c.customer_state AS state,
       AVG(CASE WHEN o.delivered_customer_ts::date > o.estimated_delivery_ts::date THEN 1.0 ELSE 0.0 END)::float8 AS late_rate,
       COUNT(*) FILTER (WHERE o.delivered_customer_ts::date > o.estimated_delivery_ts::date) AS late_orders, COUNT(*) AS orders
FROM fact_orders o JOIN dim_customer c ON c.customer_id = o.customer_id
WHERE o.order_status = 'delivered' AND o.delivered_customer_ts IS NOT NULL GROUP BY c.customer_state;

-- name: k10_seller
-- KPI: K10 Late rate by seller (B4)
-- Business question: Which sellers have the most late deliveries? (an order counts once per seller)
-- Techniques: CTE with DISTINCT pairs, join
WITH pairs AS (SELECT DISTINCT order_id, seller_id FROM fact_order_items)
SELECT p.seller_id,
       AVG(CASE WHEN o.delivered_customer_ts::date > o.estimated_delivery_ts::date THEN 1.0 ELSE 0.0 END)::float8 AS late_rate,
       COUNT(*) FILTER (WHERE o.delivered_customer_ts::date > o.estimated_delivery_ts::date) AS late_orders, COUNT(*) AS orders
FROM pairs p JOIN fact_orders o ON o.order_id = p.order_id
WHERE o.order_status = 'delivered' AND o.delivered_customer_ts IS NOT NULL GROUP BY p.seller_id;

-- name: k11_total
-- KPI: K11 Average delay (B2)
-- Business question: How many days late is a late order on average?
-- Techniques: date subtraction, FILTER
SELECT AVG(delivered_customer_ts::date - estimated_delivery_ts::date)::float8 AS avg_delay_days, COUNT(*) AS late_orders
FROM fact_orders WHERE order_status = 'delivered' AND delivered_customer_ts::date > estimated_delivery_ts::date;

-- name: k11_state
-- KPI: K11 Average delay by state (B4)
-- Business question: In which states are late orders latest?
-- Techniques: join, date subtraction
SELECT c.customer_state AS state, AVG(o.delivered_customer_ts::date - o.estimated_delivery_ts::date)::float8 AS avg_delay_days, COUNT(*) AS late_orders
FROM fact_orders o JOIN dim_customer c ON c.customer_id = o.customer_id
WHERE o.order_status = 'delivered' AND o.delivered_customer_ts::date > o.estimated_delivery_ts::date GROUP BY c.customer_state;

-- name: k11_seller
-- KPI: K11 Average delay by seller (B4)
-- Business question: Which sellers deliver latest when they are late?
-- Techniques: CTE, join, date subtraction
WITH pairs AS (SELECT DISTINCT order_id, seller_id FROM fact_order_items)
SELECT p.seller_id, AVG(o.delivered_customer_ts::date - o.estimated_delivery_ts::date)::float8 AS avg_delay_days, COUNT(*) AS late_orders
FROM pairs p JOIN fact_orders o ON o.order_id = p.order_id
WHERE o.order_status = 'delivered' AND o.delivered_customer_ts::date > o.estimated_delivery_ts::date GROUP BY p.seller_id;

-- name: k12_total
-- KPI: K12 Cancellation rate (B3)
-- Business question: What share of all orders were cancelled?
-- Techniques: aggregate, FILTER
SELECT (COUNT(*) FILTER (WHERE order_status = 'canceled'))::float8 / COUNT(*) AS cancel_rate,
       COUNT(*) FILTER (WHERE order_status = 'canceled') AS canceled, COUNT(*) AS orders
FROM fact_orders;

-- name: k12_state
-- KPI: K12 Cancellation rate by state (B3)
-- Business question: Which customer states cancel the most?
-- Techniques: join, FILTER
SELECT c.customer_state AS state, (COUNT(*) FILTER (WHERE o.order_status = 'canceled'))::float8 / COUNT(*) AS cancel_rate,
       COUNT(*) FILTER (WHERE o.order_status = 'canceled') AS canceled, COUNT(*) AS orders
FROM fact_orders o JOIN dim_customer c ON c.customer_id = o.customer_id GROUP BY c.customer_state;

-- name: k12_seller
-- KPI: K12 Cancellation rate by seller (B3)
-- Business question: Which sellers see the most cancelled orders?
-- Techniques: CTE with DISTINCT pairs, join
WITH pairs AS (SELECT DISTINCT order_id, seller_id FROM fact_order_items)
SELECT p.seller_id, (COUNT(*) FILTER (WHERE o.order_status = 'canceled'))::float8 / COUNT(*) AS cancel_rate,
       COUNT(*) FILTER (WHERE o.order_status = 'canceled') AS canceled, COUNT(*) AS orders
FROM pairs p JOIN fact_orders o ON o.order_id = p.order_id GROUP BY p.seller_id;

-- name: k12_monthly
-- KPI: K12 Cancellation rate by month (B3)
-- Business question: Is the cancellation rate rising?
-- Techniques: date function
SELECT TO_CHAR(purchase_ts, 'YYYY-MM') AS year_month, (COUNT(*) FILTER (WHERE order_status = 'canceled'))::float8 / COUNT(*) AS cancel_rate,
       COUNT(*) FILTER (WHERE order_status = 'canceled') AS canceled, COUNT(*) AS orders
FROM fact_orders GROUP BY 1;

-- name: k13_total
-- KPI: K13 Average review score (C1)
-- Business question: How satisfied are customers on average?
-- Techniques: join
SELECT AVG(review_score)::float8 AS avg_score, COUNT(*) AS reviews FROM fact_reviews;

-- name: k13_monthly
-- KPI: K13 Average review score by month (C1)
-- Business question: Is satisfaction moving over time?
-- Techniques: join, date function
SELECT TO_CHAR(o.purchase_ts, 'YYYY-MM') AS year_month, AVG(r.review_score)::float8 AS avg_score, COUNT(*) AS reviews
FROM fact_reviews r JOIN fact_orders o ON o.order_id = r.order_id GROUP BY 1;

-- name: k13_outcome
-- KPI: K13 Review score by delivery outcome (C2)
-- Business question: Do late deliveries get lower scores? (association only)
-- Techniques: join, CASE
SELECT CASE WHEN o.delivered_customer_ts::date > o.estimated_delivery_ts::date THEN 'late' ELSE 'on_time' END AS outcome,
       AVG(r.review_score)::float8 AS avg_score, COUNT(*) AS reviews
FROM fact_reviews r JOIN fact_orders o ON o.order_id = r.order_id
WHERE o.order_status = 'delivered' AND o.delivered_customer_ts IS NOT NULL GROUP BY 1;

-- name: k14_total
-- KPI: K14 Low-score share (C1)
-- Business question: What share of reviews score 1 or 2?
-- Techniques: aggregate, FILTER
SELECT (COUNT(*) FILTER (WHERE review_score <= 2))::float8 / COUNT(*) AS low_share,
       COUNT(*) FILTER (WHERE review_score <= 2) AS low_reviews, COUNT(*) AS reviews
FROM fact_reviews;

-- name: k14_distribution
-- KPI: K14 Score distribution (C1)
-- Business question: How are 1 to 5 star scores distributed?
-- Techniques: window function SUM OVER
SELECT review_score, COUNT(*) AS reviews, (COUNT(*)::float8 / SUM(COUNT(*)) OVER ()) AS share
FROM fact_reviews GROUP BY review_score;

-- name: k15_total
-- KPI: K15 Repeat purchase rate (C3)
-- Business question: What share of customers bought more than once?
-- Techniques: CTE, join, FILTER
WITH c AS (
  SELECT cu.customer_unique_id, COUNT(*) AS n
  FROM fact_orders o JOIN dim_customer cu ON cu.customer_id = o.customer_id
  WHERE o.order_status = 'delivered' GROUP BY cu.customer_unique_id
)
SELECT COUNT(*) AS customers_1plus, COUNT(*) FILTER (WHERE n >= 2) AS customers_2plus,
       (COUNT(*) FILTER (WHERE n >= 2))::float8 / COUNT(*) AS repeat_rate
FROM c;

-- name: k16_customer
-- KPI: K16 RFM scores per customer (C4)
-- Business question: Which RFM segment does each customer belong to?
-- Techniques: CTE, window function NTILE, CASE
WITH c AS (
  SELECT cu.customer_unique_id, MAX(o.purchase_ts) AS last_purchase, COUNT(*) AS frequency, SUM(o.items_price) AS monetary
  FROM fact_orders o JOIN dim_customer cu ON cu.customer_id = o.customer_id
  WHERE o.order_status = 'delivered' GROUP BY cu.customer_unique_id
), s AS (
  SELECT customer_unique_id, frequency, monetary,
         NTILE(5) OVER (ORDER BY last_purchase, customer_unique_id COLLATE "C") AS r_score,
         NTILE(5) OVER (ORDER BY monetary, customer_unique_id COLLATE "C") AS m_score
  FROM c
)
SELECT customer_unique_id, r_score, CASE WHEN frequency >= 3 THEN '3+' ELSE frequency::text END AS f_bucket, m_score,
       CASE WHEN frequency >= 2 AND r_score >= 4 THEN 'Champions'
            WHEN frequency >= 2 THEN 'Repeat Lapsing'
            WHEN r_score >= 4 AND m_score >= 4 THEN 'Recent High-Value'
            WHEN r_score >= 4 THEN 'New Customers'
            WHEN m_score >= 4 THEN 'At-Risk High-Value'
            ELSE 'Hibernating' END AS segment
FROM s;

-- name: k16_segments
-- KPI: K16 RFM segment sizes (C4)
-- Business question: How many customers and how much revenue sit in each RFM segment?
-- Techniques: CTE, window function NTILE, CASE
WITH c AS (
  SELECT cu.customer_unique_id, MAX(o.purchase_ts) AS last_purchase, COUNT(*) AS frequency, SUM(o.items_price) AS monetary
  FROM fact_orders o JOIN dim_customer cu ON cu.customer_id = o.customer_id
  WHERE o.order_status = 'delivered' GROUP BY cu.customer_unique_id
), s AS (
  SELECT frequency, monetary,
         NTILE(5) OVER (ORDER BY last_purchase, customer_unique_id COLLATE "C") AS r_score,
         NTILE(5) OVER (ORDER BY monetary, customer_unique_id COLLATE "C") AS m_score
  FROM c
)
SELECT CASE WHEN frequency >= 2 AND r_score >= 4 THEN 'Champions'
            WHEN frequency >= 2 THEN 'Repeat Lapsing'
            WHEN r_score >= 4 AND m_score >= 4 THEN 'Recent High-Value'
            WHEN r_score >= 4 THEN 'New Customers'
            WHEN m_score >= 4 THEN 'At-Risk High-Value'
            ELSE 'Hibernating' END AS segment,
       COUNT(*) AS customers, SUM(monetary) AS revenue
FROM s GROUP BY 1;

-- name: k17_state
-- KPI: K17 Regional satisfaction (C5)
-- Business question: Which customer states are least satisfied, and on how many reviews?
-- Techniques: join
SELECT c.customer_state AS state, AVG(r.review_score)::float8 AS avg_score, COUNT(*) AS reviews
FROM fact_reviews r JOIN fact_orders o ON o.order_id = r.order_id JOIN dim_customer c ON c.customer_id = o.customer_id
GROUP BY c.customer_state;

-- name: k17_category
-- KPI: K17 Category satisfaction (C5)
-- Business question: Which categories have the lowest review scores? (an order counts once per distinct category)
-- Techniques: CTE with DISTINCT pairs, join
WITH oc AS (
  SELECT DISTINCT i.order_id, p.product_category_english AS category
  FROM fact_order_items i JOIN dim_product p ON p.product_id = i.product_id
)
SELECT oc.category, AVG(r.review_score)::float8 AS avg_score, COUNT(*) AS reviews
FROM oc JOIN fact_reviews r ON r.order_id = oc.order_id GROUP BY oc.category;
