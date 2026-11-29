"""Invariants on data/processed. Run: .venv/bin/python -m pytest tests"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "scripts"))
import pandas as pd, pytest
from common import TABLES, PROC, RAW, read_proc, read_raw


@pytest.fixture(scope="module")
def t():
    return {n: read_proc(n) for n in TABLES}


def test_nine_tables_exist():
    assert sorted(p.stem for p in PROC.glob("*.csv")) == sorted(TABLES)


def test_row_counts_match_raw(t):
    assert len(t["fact_orders"]) == len(read_raw("orders"))
    assert len(t["fact_order_items"]) == len(read_raw("items"))
    assert len(t["fact_payments"]) == len(read_raw("payments"))


def test_primary_keys_unique(t):
    assert t["fact_orders"].order_id.is_unique
    assert not t["fact_order_items"].duplicated(["order_id", "order_item_id"]).any()
    assert t["fact_reviews"].order_id.is_unique
    assert t["dim_geography"].zip_code_prefix.is_unique


def test_item_price_survives_joins(t):
    fo, it = t["fact_orders"], t["fact_order_items"]
    d = fo[fo.order_status == "delivered"]
    k1 = it.merge(d[["order_id"]], on="order_id").price.sum()
    pay = t["fact_payments"].groupby("order_id").payment_value.sum().rename("paid").reset_index()
    j = it.merge(d, on="order_id").merge(t["dim_customer"], on="customer_id").merge(t["dim_product"], on="product_id").merge(t["dim_seller"], on="seller_id").merge(t["fact_reviews"][["order_id", "review_score"]], on="order_id", how="left").merge(pay, on="order_id", how="left")
    assert j.price.sum() == pytest.approx(k1, abs=0.005)


def test_late_flag_consistent(t):
    fo = t["fact_orders"]
    timed = fo[fo.is_late.notna()]
    assert ((timed.days_vs_estimate > 0) == (timed.is_late.astype(str) == "True")).all()


def test_dim_date_window(t):
    d = t["dim_date"]
    assert d[d.is_complete_month].year_month.min() == "2017-01" and d[d.is_complete_month].year_month.max() == "2018-08"
