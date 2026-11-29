"""Python KPI definitions K1-K17 (single definition, see docs/kpi_definitions.md).

compute_all(tables) returns {view_name: DataFrame}; KEYS gives each view's key columns.
"""
import numpy as np
import pandas as pd

from common import COMPLETE_FROM, COMPLETE_TO, TABLES, ntile, read_proc

KEYS = {
    "k1_total": [], "k1_monthly": ["year_month"], "k2_total": [], "k2_monthly": ["year_month"],
    "k3_total": [], "k3_monthly": ["year_month"], "k4_monthly": ["year_month"],
    "k5_category": ["category"], "k6_state": ["state"], "k7_seller": ["seller_id"], "k7_top10": [],
    "k8_total": [], "k8_state": ["state"], "k8_monthly": ["year_month"],
    "k9_total": [], "k9_state": ["state"], "k9_monthly": ["year_month"],
    "k10_total": [], "k10_state": ["state"], "k10_seller": ["seller_id"],
    "k11_total": [], "k11_state": ["state"], "k11_seller": ["seller_id"],
    "k12_total": [], "k12_state": ["state"], "k12_seller": ["seller_id"], "k12_monthly": ["year_month"],
    "k13_total": [], "k13_monthly": ["year_month"], "k13_outcome": ["outcome"],
    "k14_total": [], "k14_distribution": ["review_score"],
    "k15_total": [], "k16_segments": ["segment"], "k16_customer": ["customer_unique_id"],
    "k17_state": ["state"], "k17_category": ["category"],
}


def load_tables():
    return {n: read_proc(n) for n in TABLES}


def segment_for(r, f, m):
    if f >= 2:
        return "Champions" if r >= 4 else "Repeat Lapsing"
    if r >= 4:
        return "Recent High-Value" if m >= 4 else "New Customers"
    return "At-Risk High-Value" if m >= 4 else "Hibernating"


def rfm(t):
    fo = t["fact_orders"]
    d = fo[fo.order_status == "delivered"].merge(t["dim_customer"][["customer_id", "customer_unique_id"]], on="customer_id")
    c = d.groupby("customer_unique_id").agg(last_purchase=("purchase_ts", "max"), frequency=("order_id", "size"),
                                           monetary=("items_price", "sum")).reset_index()
    c["monetary"] = c.monetary.round(2)
    c = c.sort_values(["last_purchase", "customer_unique_id"]).reset_index(drop=True)
    c["r_score"] = ntile(len(c))
    c = c.sort_values(["monetary", "customer_unique_id"]).reset_index(drop=True)
    c["m_score"] = ntile(len(c))
    c["f_bucket"] = np.where(c.frequency >= 3, "3+", c.frequency.astype(str))
    c["segment"] = [segment_for(r, f, m) for r, f, m in zip(c.r_score, c.frequency, c.m_score)]
    return c.sort_values("customer_unique_id").reset_index(drop=True)


def compute_all(t):
    fo = t["fact_orders"].copy()
    fo["year_month"] = fo.purchase_ts.dt.strftime("%Y-%m")
    cust = t["dim_customer"][["customer_id", "customer_unique_id", "customer_state"]].rename(columns={"customer_state": "state"})
    fo = fo.merge(cust, on="customer_id")
    prod = t["dim_product"][["product_id", "product_category_english"]].rename(columns={"product_category_english": "category"})
    items = t["fact_order_items"].merge(fo[["order_id", "order_status", "year_month", "state"]], on="order_id").merge(prod, on="product_id")
    di = items[items.order_status == "delivered"]
    dl = fo[fo.order_status == "delivered"]
    out = {}

    rev = di.price.sum()
    n_orders = dl.order_id.nunique()
    out["k1_total"] = pd.DataFrame({"revenue": [rev]})
    m1 = di.groupby("year_month").price.sum().rename("revenue").reset_index()
    out["k1_monthly"] = m1
    out["k2_total"] = pd.DataFrame({"orders": [n_orders]})
    m2 = dl.groupby("year_month").order_id.nunique().rename("orders").reset_index()
    out["k2_monthly"] = m2
    out["k3_total"] = pd.DataFrame({"aov": [rev / n_orders]})
    m3 = m1.merge(m2, on="year_month")
    out["k3_monthly"] = pd.DataFrame({"year_month": m3.year_month, "aov": m3.revenue / m3.orders})

    w = m1[(m1.year_month >= COMPLETE_FROM) & (m1.year_month <= COMPLETE_TO)].sort_values("year_month").copy()
    w["prior_revenue"] = w.revenue.shift(1)
    w["mom_growth"] = (w.revenue - w.prior_revenue) / w.prior_revenue
    out["k4_monthly"] = w.dropna(subset=["prior_revenue"]).reset_index(drop=True)

    for name, col, key in (("k5_category", "category", "category"), ("k6_state", "state", "state")):
        g = di.groupby(col).price.sum().rename("revenue").reset_index().rename(columns={col: key})
        g["share"] = g.revenue / rev
        out[name] = g
    s = di.groupby("seller_id").price.sum().round(2).rename("revenue").reset_index().sort_values(["revenue", "seller_id"], ascending=[False, True]).reset_index(drop=True)
    s["share"] = s.revenue / rev
    s["rank"] = np.arange(1, len(s) + 1)
    s["cum_share"] = s.share.cumsum()
    out["k7_seller"] = s
    out["k7_top10"] = pd.DataFrame({"top10_share": [s.revenue.head(10).sum() / rev]})

    tm = dl[dl.delivery_days.notna()].copy()
    tm["late"] = tm.days_vs_estimate > 0
    tm["delay"] = np.where(tm.late, tm.days_vs_estimate, np.nan)
    out["k8_total"] = pd.DataFrame({"avg_days": [tm.delivery_days.mean()], "median_days": [tm.delivery_days.median()], "orders": [len(tm)]})
    out["k8_state"] = tm.groupby("state").agg(avg_days=("delivery_days", "mean"), orders=("order_id", "size")).reset_index()
    out["k8_monthly"] = tm.groupby("year_month").agg(avg_days=("delivery_days", "mean"), orders=("order_id", "size")).reset_index()
    out["k9_total"] = pd.DataFrame({"ontime_rate": [1 - tm.late.mean()], "orders": [len(tm)]})
    out["k9_state"] = tm.groupby("state").agg(ontime_rate=("late", lambda s: 1 - s.mean()), orders=("order_id", "size")).reset_index()
    out["k9_monthly"] = tm.groupby("year_month").agg(ontime_rate=("late", lambda s: 1 - s.mean()), orders=("order_id", "size")).reset_index()
    out["k10_total"] = pd.DataFrame({"late_rate": [tm.late.mean()], "late_orders": [int(tm.late.sum())], "orders": [len(tm)]})
    out["k10_state"] = tm.groupby("state").agg(late_rate=("late", "mean"), late_orders=("late", "sum"), orders=("order_id", "size")).reset_index()
    out["k10_state"]["late_orders"] = out["k10_state"].late_orders.astype(int)
    lt = tm[tm.late]
    out["k11_total"] = pd.DataFrame({"avg_delay_days": [lt.delay.mean()], "late_orders": [len(lt)]})
    out["k11_state"] = lt.groupby("state").agg(avg_delay_days=("delay", "mean"), late_orders=("order_id", "size")).reset_index()

    pairs = items[["order_id", "seller_id"]].drop_duplicates().merge(fo[["order_id", "order_status", "delivery_days", "days_vs_estimate", "is_delivered"]], on="order_id")
    pt = pairs[(pairs.order_status == "delivered") & pairs.delivery_days.notna()].copy()
    pt["late"] = pt.days_vs_estimate > 0
    ks = pt.groupby("seller_id").agg(late_rate=("late", "mean"), late_orders=("late", "sum"), orders=("order_id", "size")).reset_index()
    ks["late_orders"] = ks.late_orders.astype(int)
    out["k10_seller"] = ks
    out["k11_seller"] = pt[pt.late].assign(delay=lambda x: x.days_vs_estimate).groupby("seller_id").agg(avg_delay_days=("delay", "mean"), late_orders=("order_id", "size")).reset_index()

    fo["canceled"] = fo.order_status == "canceled"
    out["k12_total"] = pd.DataFrame({"cancel_rate": [fo.canceled.mean()], "canceled": [int(fo.canceled.sum())], "orders": [len(fo)]})
    def cr(df, by):
        g = df.groupby(by).agg(cancel_rate=("canceled", "mean"), canceled=("canceled", "sum"), orders=("order_id", "size")).reset_index()
        g["canceled"] = g.canceled.astype(int)
        return g
    out["k12_state"] = cr(fo, "state")
    out["k12_monthly"] = cr(fo, "year_month")
    ps = pairs.assign(canceled=pairs.order_status == "canceled")
    out["k12_seller"] = cr(ps, "seller_id")

    rv = t["fact_reviews"].merge(fo[["order_id", "year_month", "state", "order_status", "delivery_days", "days_vs_estimate"]], on="order_id")
    out["k13_total"] = pd.DataFrame({"avg_score": [rv.review_score.mean()], "reviews": [len(rv)]})
    out["k13_monthly"] = rv.groupby("year_month").agg(avg_score=("review_score", "mean"), reviews=("order_id", "size")).reset_index()
    ro = rv[(rv.order_status == "delivered") & rv.delivery_days.notna()].assign(outcome=lambda x: np.where(x.days_vs_estimate > 0, "late", "on_time"))
    out["k13_outcome"] = ro.groupby("outcome").agg(avg_score=("review_score", "mean"), reviews=("order_id", "size")).reset_index()
    low = (rv.review_score <= 2)
    out["k14_total"] = pd.DataFrame({"low_share": [low.mean()], "low_reviews": [int(low.sum())], "reviews": [len(rv)]})
    dist = rv.groupby("review_score").size().rename("reviews").reset_index()
    dist["share"] = dist.reviews / dist.reviews.sum()
    out["k14_distribution"] = dist

    c1 = dl.groupby("customer_unique_id").size()
    out["k15_total"] = pd.DataFrame({"customers_1plus": [len(c1)], "customers_2plus": [int((c1 >= 2).sum())], "repeat_rate": [(c1 >= 2).mean()]})
    c = rfm(t)
    out["k16_customer"] = c[["customer_unique_id", "r_score", "f_bucket", "m_score", "segment"]]
    out["k16_segments"] = c.groupby("segment").agg(customers=("customer_unique_id", "size"), revenue=("monetary", "sum")).reset_index()
    out["k17_state"] = rv.groupby("state").agg(avg_score=("review_score", "mean"), reviews=("order_id", "size")).reset_index()
    oc = items[["order_id", "category"]].drop_duplicates().merge(t["fact_reviews"][["order_id", "review_score"]], on="order_id")
    out["k17_category"] = oc.groupby("category").agg(avg_score=("review_score", "mean"), reviews=("order_id", "size")).reset_index()
    return out
