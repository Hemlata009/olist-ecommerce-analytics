"""Theme files and the expected-value table for the Power BI check page (values come from the Python KPI code)."""
import json

import pandas as pd

import kpis
from common import ROOT

PB = ROOT / "powerbi"
CAT_LIGHT = ["#3B6FB6", "#E69F00", "#7B5EA7", "#6B7280", "#8C564B", "#D6629B", "#17A2B8", "#B59B2E"]
CAT_DARK = ["#6E9BD9", "#F2B84B", "#A58BCB", "#9CA3AF", "#B58476", "#E58BB8", "#4FC3D6", "#D4BE5A"]
themes = {
    "theme_light.json": {"name": "Olist Light", "dataColors": CAT_LIGHT, "background": "#FFFFFF", "foreground": "#1F2937", "tableAccent": "#3B6FB6",
                         "good": "#2E8B57", "bad": "#C0392B", "neutral": "#6B7280", "maximum": "#3B6FB6", "minimum": "#DCE6F5"},
    "theme_dark.json": {"name": "Olist Dark", "dataColors": CAT_DARK, "background": "#111827", "foreground": "#F3F4F6", "tableAccent": "#6E9BD9",
                        "good": "#4CC38A", "bad": "#F0736A", "neutral": "#9CA3AF", "maximum": "#6E9BD9", "minimum": "#1F2D4A"},
}
for name, body in themes.items():
    (PB / name).write_text(json.dumps(body, indent=2))

v = kpis.compute_all(kpis.load_tables())
rows = []
def add(measure, ctx, val):
    rows.append({"measure": measure, "filter_context": ctx, "expected_value": val})
sc = lambda k, c: float(v[k][c].iloc[0])
for m, k, c in (("K1 Revenue", "k1_total", "revenue"), ("K2 Orders", "k2_total", "orders"), ("K3 AOV", "k3_total", "aov"),
                ("K7 Top10 Share", "k7_top10", "top10_share"), ("K8 Avg Delivery Days", "k8_total", "avg_days"), ("K8 Median Delivery Days", "k8_total", "median_days"),
                ("Timed Orders", "k9_total", "orders"), ("K9 On-Time Rate", "k9_total", "ontime_rate"), ("K10 Late Rate", "k10_total", "late_rate"),
                ("Late Orders", "k10_total", "late_orders"), ("K11 Avg Delay Days", "k11_total", "avg_delay_days"), ("K12 Canceled Orders", "k12_total", "canceled"),
                ("K12 Cancellation Rate", "k12_total", "cancel_rate"), ("K13 Avg Review Score", "k13_total", "avg_score"), ("K13 Reviews", "k13_total", "reviews"),
                ("K14 Low-Score Share", "k14_total", "low_share"), ("K15 Customers 1+", "k15_total", "customers_1plus"), ("K15 Customers 2+", "k15_total", "customers_2plus"),
                ("K15 Repeat Rate", "k15_total", "repeat_rate")):
    add(m, "none", sc(k, c))
for st in ("SP", "RJ", "BA"):
    s6 = v["k6_state"].set_index("state"); add("K1 Revenue", f"customer_state = {st}", s6.revenue[st]); add("K6 Region Share", f"customer_state = {st}", s6.share[st])
    add("K10 Late Rate", f"customer_state = {st}", v["k10_state"].set_index("state").late_rate[st]); add("K13 Avg Review Score", f"customer_state = {st}", v["k17_state"].set_index("state").avg_score[st])
for mth in ("2017-11", "2018-05"):
    add("K1 Revenue", f"year_month = {mth}", v["k1_monthly"].set_index("year_month").revenue[mth]); add("K4 MoM Growth", f"year_month = {mth}", v["k4_monthly"].set_index("year_month").mom_growth[mth])
cat = v["k5_category"].sort_values("revenue", ascending=False).iloc[0]
add("K5 Category Share", f"product_category_english = {cat.category}", cat.share)
s = v["k7_seller"].iloc[0]
add("K1 Revenue", f"seller_id = {s.seller_id}", s.revenue); add("K7 Cumulative Share", f"seller_id = {s.seller_id}", s.cum_share)
oc = v["k13_outcome"].set_index("outcome")
add("K13 Avg Score Late", "none", oc.avg_score["late"]); add("K13 Avg Score On-Time", "none", oc.avg_score["on_time"])
for sg, r in v["k16_segments"].set_index("segment").iterrows():
    add("K16 Segment Customers", f"segment = {sg}", r.customers)
chk = pd.DataFrame(rows); chk["expected_value"] = chk.expected_value.round(6)
chk.to_csv(PB / "check_page_expected_values.csv", index=False)
print(len(chk), "check rows")
