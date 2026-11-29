# Schema diagram

PNG: [schema.png](schema.png) (rendered from schema.mmd with mmdc).

![schema](schema.png)

```mermaid
erDiagram
    dim_customer ||--o{ fact_orders : places
    dim_date ||--o{ fact_orders : purchase_date
    fact_orders ||--|{ fact_order_items : contains
    fact_orders ||--o{ fact_payments : paid_by
    fact_orders ||--o| fact_reviews : reviewed_in
    dim_product ||--o{ fact_order_items : sold_as
    dim_seller ||--o{ fact_order_items : sold_by
    dim_geography ||--o{ dim_customer : locates
    dim_geography ||--o{ dim_seller : locates

    fact_orders {
        text order_id PK
        text customer_id FK
        text order_status
        timestamp purchase_ts
        int purchase_date_key FK
        numeric items_price
        numeric payment_total
        numeric delivery_days
        int days_vs_estimate
        bool is_late
    }
    fact_order_items {
        text order_id PK
        int order_item_id PK
        text product_id FK
        text seller_id FK
        numeric price
        numeric freight_value
    }
    fact_payments {
        text order_id PK
        int payment_sequential PK
        text payment_type
        numeric payment_value
    }
    fact_reviews {
        text order_id PK
        int review_score
        timestamp review_answer_ts
    }
    dim_customer {
        text customer_id PK
        text customer_unique_id
        text customer_state
        text customer_zip_code_prefix FK
    }
    dim_seller {
        text seller_id PK
        text seller_state
        text seller_zip_code_prefix FK
    }
    dim_product {
        text product_id PK
        text product_category_english
    }
    dim_date {
        int date_key PK
        date date
        text year_month
        bool is_complete_month
    }
    dim_geography {
        text zip_code_prefix PK
        numeric lat
        numeric lng
        text state
    }
```
