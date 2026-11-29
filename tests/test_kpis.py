import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "scripts"))
import pandas as pd
import pytest
import kpis
from common import ntile


@pytest.fixture(scope="module")
def v():
    return kpis.compute_all(kpis.load_tables())


def test_seller_rank_ties_are_deterministic(v):
    s = v["k7_seller"]
    assert s.revenue.round(2).eq(s.revenue).all()
    assert s["rank"].is_unique
    assert (s.sort_values(["revenue", "seller_id"], ascending=[False, True])["rank"].values == range(1, len(s) + 1)).all()


def test_shares_sum_to_one(v):
    for k in ("k5_category", "k6_state", "k7_seller"):
        assert v[k].share.sum() == pytest.approx(1.0, abs=1e-9)


def test_on_time_plus_late_is_one(v):
    assert v["k9_total"].ontime_rate[0] + v["k10_total"].late_rate[0] == pytest.approx(1.0, abs=1e-12)


def test_k1_monthly_sums_to_total(v):
    assert v["k1_monthly"].revenue.sum() == pytest.approx(v["k1_total"].revenue[0], abs=0.01)


def test_k4_only_complete_months(v):
    m = v["k4_monthly"]
    assert m.year_month.min() == "2017-02" and m.year_month.max() == "2018-08" and len(m) == 19


def test_ntile_matches_postgres_semantics():
    assert list(ntile(7, 5)) == [1, 1, 2, 2, 3, 4, 5]
    assert list(ntile(10, 5)) == [1, 1, 2, 2, 3, 3, 4, 4, 5, 5]


def test_rfm_covers_every_delivered_customer(v):
    assert v["k16_segments"].customers.sum() == v["k15_total"].customers_1plus[0]
