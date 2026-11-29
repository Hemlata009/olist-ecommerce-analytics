"""Shared paths and helpers for the Olist analytics project."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"
RES = ROOT / "reports" / "results"
FIG = ROOT / "reports" / "figures"
for _p in (PROC, RES, FIG):
    _p.mkdir(parents=True, exist_ok=True)

RAW_FILES = {
    "orders": "olist_orders_dataset.csv",
    "items": "olist_order_items_dataset.csv",
    "payments": "olist_order_payments_dataset.csv",
    "reviews": "olist_order_reviews_dataset.csv",
    "customers": "olist_customers_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "products": "olist_products_dataset.csv",
    "translation": "product_category_name_translation.csv",
    "geolocation": "olist_geolocation_dataset.csv",
}
ORDER_TS = [
    "order_purchase_timestamp",
    "order_approved_at",
    "order_delivered_carrier_date",
    "order_delivered_customer_date",
    "order_estimated_delivery_date",
]
TABLES = [
    "fact_orders", "fact_order_items", "fact_payments", "fact_reviews",
    "dim_customer", "dim_seller", "dim_product", "dim_date", "dim_geography",
]
# K4 window: months with a full month of trading (evidence in notebooks/01_exploration)
COMPLETE_FROM, COMPLETE_TO = "2017-01", "2018-08"


def read_raw(key, **kw):
    if key == "orders":
        kw.setdefault("parse_dates", ORDER_TS)
    if key == "reviews":
        kw.setdefault("parse_dates", ["review_creation_date", "review_answer_timestamp"])
    if key == "items":
        kw.setdefault("parse_dates", ["shipping_limit_date"])
    if key in ("customers", "sellers"):
        kw.setdefault("dtype", {"customer_zip_code_prefix": str, "seller_zip_code_prefix": str})
    if key == "geolocation":
        kw.setdefault("dtype", {"geolocation_zip_code_prefix": str})
    return pd.read_csv(RAW / RAW_FILES[key], **kw)


def read_proc(name, **kw):
    cols = pd.read_csv(PROC / f"{name}.csv", nrows=0).columns
    dtype = {c: str for c in cols if "zip" in c}
    parse = [c for c in cols if c.endswith("_ts") or c in ("date", "month_start")]
    return pd.read_csv(PROC / f"{name}.csv", dtype=dtype, parse_dates=parse, **kw)


def save_df(df, name):
    df.to_csv(RES / f"{name}.csv", index=False)
    return df


def save_json(obj, name):
    (RES / f"{name}.json").write_text(json.dumps(obj, indent=2, default=str))
    return obj


def load_json(name):
    return json.loads((RES / f"{name}.json").read_text())


def ntile(n, k=5):
    """Bucket numbers 1..k for n rows sorted ascending; matches PostgreSQL NTILE(k)."""
    q, r = divmod(n, k)
    big = r * (q + 1)
    i = np.arange(n)
    if q == 0:
        return i + 1
    return np.where(i < big, i // (q + 1) + 1, r + (i - big) // q + 1)
