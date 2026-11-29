"""Python replica of powerbi/dax_measures.dax evaluated over the exported CSVs in powerbi/data/.

Each view is "the measure evaluated once per value of a slicer column", so it is a groupby over the
facts joined along the model's relationships (dimension -> fact, orders -> items/reviews). BLANK rules follow DAX.
"""
import numpy as np
import pandas as pd

from common import COMPLETE_FROM, COMPLETE_TO, ROOT, TABLES

PB = ROOT / "powerbi" / "data"
BOOL = {"True": True, "False": False}


def load():
    t = {}
    for n in TABLES + ["rfm_customer"]:
        head = pd.read_csv(PB / f"{n}.csv", nrows=0).columns
        t[n] = pd.read_csv(PB / f"{n}.csv", dtype={c: str for c in head if "zip" in c or c == "f_bucket"})
    for c in ("is_delivered",):
        t["fact_orders"][c] = t["fact_orders"][c].astype(str).map(BOOL)
    t["dim_date"]["is_complete_month"] = t["dim_date"].is_complete_month.astype(str).map(BOOL)
    return t


def model(t):
    o = t["fact_orders"].merge(t["dim_customer"][["customer_id", "customer_unique_id", "customer_state"]], on="customer_id", how="left")
    o = o.merge(t["dim_date"][["date_key", "year_month"]].rename(columns={"date_key": "purchase_date_key"}), on="purchase_date_key", how="left")
    ocols = ["order_id", "order_status", "year_month", "customer_state", "customer_unique_id"]
    i = t["fact_order_items"].merge(o[ocols], on="order_id", how="left")
    i = i.merge(t["dim_product"][["product_id", "product_category_english"]], on="product_id", how="left")
    r = t["fact_reviews"].merge(o[ocols + ["delivery_days", "days_vs_estimate"]], on="order_id", how="left")
    return o, i, r


# ---- measures (names match the DAX file) ----
def k1(i):
    d = i[i.order_status == "delivered"]
    return d.price.sum() if len(d) else np.nan

def k2(o):
    d = o[o.order_status == "delivered"]
    return d.order_id.nunique() if len(d) else np.nan

def timed(o):
    return o[(o.order_status == "delivered") & o.delivery_days.notna()]

def late(o):
    x = timed(o)
    return x[x.days_vs_estimate.notna() & (x.days_vs_estimate > 0)]

def k9(o):
    n = len(timed(o))
    return (n - len(late(o))) / n if n else np.nan

def k10(o):
    n = len(timed(o))
    return len(late(o)) / n if n else np.nan

def k11(o):
    l = late(o)
    return l.days_vs_estimate.mean() if len(l) else np.nan

def k12(o):
    return (o.order_status == "canceled").sum() / len(o) if len(o) else np.nan

def seller_orders(o, i, seller_id):
    ids = i.loc[i.seller_id == seller_id, "order_id"].unique()
    return o[o.order_id.isin(ids)]


def compute_all():
    t = load()
    o, i, r = model(t)
    out = {}
    tot = k1(i)
    out["k1_total"] = pd.DataFrame({"revenue": [tot]})
    out["k1_monthly"] = pd.DataFrame([(m, k1(g)) for m, g in i.groupby("year_month") if not np.isnan(k1(g))], columns=["year_month", "revenue"])
    out["k2_total"] = pd.DataFrame({"orders": [k2(o)]})
    out["k2_monthly"] = pd.DataFrame([(m, k2(g)) for m, g in o.groupby("year_month") if not np.isnan(k2(g))], columns=["year_month", "orders"])
    out["k3_total"] = pd.DataFrame({"aov": [tot / k2(o)]})
    mo = out["k1_monthly"].merge(out["k2_monthly"])
    out["k3_monthly"] = pd.DataFrame({"year_month": mo.year_month, "aov": mo.revenue / mo.orders})

    complete = set(t["dim_date"][t["dim_date"].is_complete_month].year_month)
    rev = dict(zip(out["k1_monthly"].year_month, out["k1_monthly"].revenue))
    rows = []
    for m in sorted(complete):
        prev = (pd.Period(m) - 1).strftime("%Y-%m")
        if m in rev and prev in complete and prev in rev:
            rows.append((m, rev[m], rev[prev], (rev[m] - rev[prev]) / rev[prev]))
    out["k4_monthly"] = pd.DataFrame(rows, columns=["year_month", "revenue", "prior_revenue", "mom_growth"])

    def share(df, col, name):
        g = pd.DataFrame([(k, k1(x)) for k, x in df.groupby(col)], columns=[name, "revenue"]).dropna()
        g["share"] = g.revenue / tot
        return g
    out["k5_category"] = share(i, "product_category_english", "category")
    out["k6_state"] = share(i, "customer_state", "state")

    sel = t["dim_seller"][["seller_id"]].copy()
    srev = i.groupby("seller_id").apply(lambda g: round(k1(g), 2) if len(g[g.order_status == "delivered"]) else 0.0, include_groups=False)
    sel["seller_revenue"] = sel.seller_id.map(srev).fillna(0.0)
    s = sel.sort_values(["seller_revenue", "seller_id"], ascending=[False, True]).reset_index(drop=True)
    s["revenue_rank"] = np.arange(1, len(s) + 1)
    s = s[s.seller_revenue > 0]
    s_out = pd.DataFrame({"seller_id": s.seller_id, "revenue": s.seller_revenue, "share": s.seller_revenue / tot, "rank": s.revenue_rank})
    s_out["cum_share"] = s.seller_revenue.cumsum() / tot
    out["k7_seller"] = s_out.reset_index(drop=True)
    out["k7_top10"] = pd.DataFrame({"top10_share": [s[s.revenue_rank <= 10].seller_revenue.sum() / tot]})

    tm = timed(o)
    out["k8_total"] = pd.DataFrame({"avg_days": [o[o.order_status == "delivered"].delivery_days.mean()], "median_days": [o[o.order_status == "delivered"].delivery_days.median()], "orders": [len(tm)]})
    def by(df, col, name, fn):
        return pd.DataFrame([(k, *fn(g)) for k, g in df.groupby(col)], columns=[name] + FN_COLS[fn])
    FN_COLS = {}
    def f8(g): d = g[g.order_status == "delivered"]; return d.delivery_days.mean(), len(timed(g))
    def f9(g): return k9(g), len(timed(g))
    def f10(g): return k10(g), len(late(g)), len(timed(g))
    def f11(g): return k11(g), len(late(g))
    def f12(g): return k12(g), int((g.order_status == "canceled").sum()), len(g)
    FN_COLS.update({f8: ["avg_days", "orders"], f9: ["ontime_rate", "orders"], f10: ["late_rate", "late_orders", "orders"], f11: ["avg_delay_days", "late_orders"], f12: ["cancel_rate", "canceled", "orders"]})
    def keep(df, cols): return df.dropna(subset=[cols[0]]).reset_index(drop=True)
    for suffix, col, name in (("state", "customer_state", "state"), ("monthly", "year_month", "year_month")):
        if suffix == "state":
            out["k8_state"] = keep(by(tm.assign(order_status="delivered"), col, name, f8), ["avg_days"])
            out["k9_state"] = keep(by(o, col, name, f9), ["ontime_rate"]); out["k10_state"] = keep(by(o, col, name, f10), ["late_rate"]); out["k11_state"] = keep(by(o, col, name, f11), ["avg_delay_days"])
            out["k12_state"] = by(o, col, name, f12)
        else:
            out["k8_monthly"] = keep(by(tm.assign(order_status="delivered"), col, name, f8), ["avg_days"])
            out["k9_monthly"] = keep(by(o, col, name, f9), ["ontime_rate"]); out["k12_monthly"] = by(o, col, name, f12)
    out["k9_total"] = pd.DataFrame({"ontime_rate": [k9(o)], "orders": [len(tm)]})
    out["k10_total"] = pd.DataFrame({"late_rate": [k10(o)], "late_orders": [len(late(o))], "orders": [len(tm)]})
    out["k11_total"] = pd.DataFrame({"avg_delay_days": [k11(o)], "late_orders": [len(late(o))]})
    out["k12_total"] = pd.DataFrame({"cancel_rate": [k12(o)], "canceled": [int((o.order_status == "canceled").sum())], "orders": [len(o)]})

    so = {sid: seller_orders(o, i, sid) for sid in i.seller_id.unique()}
    out["k10_seller"] = keep(pd.DataFrame([(sid, *f10(g)) for sid, g in so.items()], columns=["seller_id", "late_rate", "late_orders", "orders"]), ["late_rate"])
    out["k11_seller"] = keep(pd.DataFrame([(sid, *f11(g)) for sid, g in so.items()], columns=["seller_id", "avg_delay_days", "late_orders"]), ["avg_delay_days"])
    out["k12_seller"] = pd.DataFrame([(sid, *f12(g)) for sid, g in so.items()], columns=["seller_id", "cancel_rate", "canceled", "orders"])

    out["k13_total"] = pd.DataFrame({"avg_score": [r.review_score.mean()], "reviews": [len(r)]})
    out["k13_monthly"] = pd.DataFrame([(m, g.review_score.mean(), len(g)) for m, g in r.groupby("year_month")], columns=["year_month", "avg_score", "reviews"])
    def outcome(g, late_flag):
        x = g[(g.order_status == "delivered") & g.days_vs_estimate.notna()]
        x = x[x.days_vs_estimate > 0] if late_flag else x[x.days_vs_estimate <= 0]
        return x.review_score.mean(), len(x)
    out["k13_outcome"] = pd.DataFrame([("late", *outcome(r, True)), ("on_time", *outcome(r, False))], columns=["outcome", "avg_score", "reviews"])
    out["k14_total"] = pd.DataFrame({"low_share": [(r.review_score <= 2).sum() / len(r)], "low_reviews": [int((r.review_score <= 2).sum())], "reviews": [len(r)]})
    out["k14_distribution"] = pd.DataFrame([(s_, len(g), len(g) / len(r)) for s_, g in r.groupby("review_score")], columns=["review_score", "reviews", "share"])

    dn = o[o.order_status == "delivered"].groupby("customer_unique_id").size()
    out["k15_total"] = pd.DataFrame({"customers_1plus": [int((dn >= 1).sum())], "customers_2plus": [int((dn >= 2).sum())], "repeat_rate": [(dn >= 2).sum() / (dn >= 1).sum()]})
    rf = t["rfm_customer"]
    out["k16_customer"] = rf[["customer_unique_id", "r_score", "f_bucket", "m_score", "segment"]]
    out["k16_segments"] = rf.groupby("segment").agg(customers=("customer_unique_id", "size"), revenue=("monetary", "sum")).reset_index()
    out["k17_state"] = pd.DataFrame([(k, g.review_score.mean(), len(g)) for k, g in r.groupby("customer_state")], columns=["state", "avg_score", "reviews"])
    oc = i[["order_id", "product_category_english"]].drop_duplicates().merge(t["fact_reviews"][["order_id", "review_score"]], on="order_id")
    out["k17_category"] = pd.DataFrame([(k, g.review_score.mean(), len(g)) for k, g in oc.groupby("product_category_english")], columns=["category", "avg_score", "reviews"])
    return out
