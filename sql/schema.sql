-- PostgreSQL schema for the Olist star schema (database: olist).
-- Business question: none; this file only defines structure. Applied by sql/load.sh.
-- Re-runnable: drops and recreates all nine tables.

DROP TABLE IF EXISTS fact_reviews, fact_payments, fact_order_items, fact_orders,
                     dim_customer, dim_seller, dim_product, dim_date, dim_geography CASCADE;

CREATE TABLE dim_geography (
    zip_code_prefix text PRIMARY KEY,
    lat             double precision,
    lng             double precision,
    geo_points      integer NOT NULL,
    city            text,
    state           text
);

CREATE TABLE dim_customer (
    customer_id              text PRIMARY KEY,
    customer_unique_id       text NOT NULL,
    customer_zip_code_prefix text REFERENCES dim_geography,
    customer_city            text,
    customer_state           text
);

CREATE TABLE dim_seller (
    seller_id              text PRIMARY KEY,
    seller_zip_code_prefix text REFERENCES dim_geography,
    seller_city            text,
    seller_state           text
);

CREATE TABLE dim_product (
    product_id               text PRIMARY KEY,
    product_category_name    text,
    product_category_english text NOT NULL,
    name_length              numeric,
    description_length       numeric,
    photos_qty               numeric,
    weight_g                 numeric,
    length_cm                numeric,
    height_cm                numeric,
    width_cm                 numeric
);

CREATE TABLE dim_date (
    date_key          integer PRIMARY KEY,
    date              date NOT NULL,
    year              integer,
    quarter           integer,
    month             integer,
    month_name        text,
    year_month        text,
    month_start       date,
    day_of_week       integer,
    day_name          text,
    is_weekend        boolean,
    is_complete_month boolean
);

CREATE TABLE fact_orders (
    order_id              text PRIMARY KEY,
    customer_id           text NOT NULL REFERENCES dim_customer,
    order_status          text NOT NULL,
    purchase_ts           timestamp NOT NULL,
    approved_ts           timestamp,
    carrier_ts            timestamp,
    delivered_customer_ts timestamp,
    estimated_delivery_ts timestamp,
    purchase_date_key     integer REFERENCES dim_date,
    delivered_date_key    integer REFERENCES dim_date,
    estimated_date_key    integer REFERENCES dim_date,
    item_count            integer NOT NULL,
    items_price           numeric(14,2) NOT NULL,
    freight_total         numeric(14,2) NOT NULL,
    payment_total         numeric(14,2),
    payment_rows          integer NOT NULL,
    payment_variance      numeric(14,2),
    is_delivered          boolean NOT NULL,
    delivery_days         double precision,
    days_vs_estimate      integer,
    is_late               boolean
);

CREATE TABLE fact_order_items (
    order_id          text NOT NULL REFERENCES fact_orders,
    order_item_id     integer NOT NULL,
    product_id        text NOT NULL REFERENCES dim_product,
    seller_id         text NOT NULL REFERENCES dim_seller,
    shipping_limit_ts timestamp,
    price             numeric(12,2) NOT NULL,
    freight_value     numeric(12,2) NOT NULL,
    PRIMARY KEY (order_id, order_item_id)
);

CREATE TABLE fact_payments (
    order_id             text NOT NULL REFERENCES fact_orders,
    payment_sequential   integer NOT NULL,
    payment_type         text,
    payment_installments integer,
    payment_value        numeric(12,2) NOT NULL,
    PRIMARY KEY (order_id, payment_sequential)
);

CREATE TABLE fact_reviews (
    order_id            text PRIMARY KEY REFERENCES fact_orders,
    review_id           text NOT NULL,
    review_score        integer NOT NULL CHECK (review_score BETWEEN 1 AND 5),
    has_comment_title   boolean,
    has_comment_message boolean,
    review_creation_ts  timestamp,
    review_answer_ts    timestamp,
    reviews_for_order   integer
);

CREATE INDEX ix_items_seller  ON fact_order_items (seller_id);
CREATE INDEX ix_items_product ON fact_order_items (product_id);
CREATE INDEX ix_orders_cust   ON fact_orders (customer_id);
CREATE INDEX ix_orders_status ON fact_orders (order_status);
