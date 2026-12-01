"""Builds excel/olist_validation_kpi.xlsx. Usage: build_excel.py [values.json]
Pass 1 writes formulas only; after LibreOffice recalculates them, pass 2 embeds those results as cached values."""
import json
import sys

import numpy as np
import pandas as pd
import xlsxwriter

import kpis
from common import PROC, RES, ROOT

OUT = ROOT / "excel" / "olist_validation_kpi.xlsx"
cache = json.loads(open(sys.argv[1]).read()) if len(sys.argv) > 1 else {}

t = kpis.load_tables()
V = kpis.compute_all(t)
fo = t["fact_orders"].merge(t["dim_customer"][["customer_id", "customer_state"]], on="customer_id")
fo["year_month"] = fo.purchase_ts.dt.strftime("%Y-%m")
fo = fo.sort_values("order_id").reset_index(drop=True)
it = t["fact_order_items"].merge(fo[["order_id", "order_status"]], on="order_id").merge(t["dim_product"][["product_id", "product_category_english"]], on="product_id")
rv = t["fact_reviews"][["order_id", "review_score"]]
NO, NI, NR = len(fo), len(it), len(rv)
lo, li, lr = NO + 1, NI + 1, NR + 1


def rg(sheet, col, a, b):
    return sheet + "!$" + col + "$" + str(a) + ":$" + col + "$" + str(b)


wb = xlsxwriter.Workbook(str(OUT), {"use_future_functions": True})
hdr = wb.add_format({"bold": True, "bg_color": "#DCE6F5", "border": 1})
num2 = wb.add_format({"num_format": "#,##0.00"}); num6 = wb.add_format({"num_format": "0.000000"}); pct = wb.add_format({"num_format": "0.0000%"})
wrap = wb.add_format({"text_wrap": True, "valign": "top"})
ok_fmt = wb.add_format({"font_color": "#2E8B57", "bold": True}); bad_fmt = wb.add_format({"font_color": "#C0392B", "bold": True})


def put_sheet(name, df, cols):
    ws = wb.add_worksheet(name)
    ws.write_row(0, 0, cols, hdr)
    for j, c in enumerate(cols):
        col = df[c]
        if col.dtype.kind in "if":
            for i, v in enumerate(col.to_numpy()):
                if not np.isnan(v):
                    ws.write_number(i + 1, j, float(v))
        else:
            for i, v in enumerate(col.astype(str).to_numpy()):
                ws.write_string(i + 1, j, v)
    ws.freeze_panes(1, 0)
    ws.set_column(0, len(cols) - 1, 16)
    return ws


def F(ws, cell, formula, fmt=None):
    ws.write_formula(cell, formula, fmt, cache.get(ws.get_name() + "!" + cell, 0))


readme = wb.add_worksheet("README")
kpi = wb.add_worksheet("KPI"); mon = wb.add_worksheet("Monthly"); sta = wb.add_worksheet("State"); cat = wb.add_worksheet("Category")
lk = wb.add_worksheet("Lookup_Check"); dc = wb.add_worksheet("Data_Checks")
orders_ws = put_sheet("Orders", fo[["order_id", "order_status", "year_month", "customer_state", "item_count", "items_price", "payment_variance", "delivery_days", "days_vs_estimate"]],
          ["order_id", "order_status", "year_month", "customer_state", "item_count", "items_price", "payment_variance", "delivery_days", "days_vs_estimate"])
orders_ws.write_string(0, 9, "is_late", hdr)
for r in range(2, lo + 1):  # helper for the late-rate pivot: blank when the order has no delivery date
    orders_ws.write_formula(r - 1, 9, '=IF(I%d="","",--(I%d>0))' % (r, r), None, "")
put_sheet("Items", it[["order_id", "order_status", "seller_id", "product_category_english", "price"]], ["order_id", "order_status", "seller_id", "product_category_english", "price"])
put_sheet("Reviews", rv, ["order_id", "review_score"])
O = lambda c: rg("Orders", c, 2, lo)
I = lambda c: rg("Items", c, 2, li)
R = lambda c: rg("Reviews", c, 2, lr)

readme.set_column(0, 0, 110)
for i, line in enumerate([
    "Olist validation and KPI workbook (built by scripts/build_excel.py from data/processed).",
    "Sheets Orders, Items, Reviews hold the data (Orders sorted by order_id). All other sheets are live formulas.",
    "KPI: K1-K3 and K8-K14 recomputed with SUMIFS / COUNTIFS / AVERAGEIFS and compared with the Python value (column D, written by the build script from scripts/kpis.py).",
    "Monthly, State, Category: K1, K4, K5, K6 recomputed per slice and compared with Python.",
    "Lookup_Check: XLOOKUP of 30 sample orders against Orders and Reviews, price cross-checked against Items (SUMIFS), plus one deliberately missing id.",
    "Data_Checks: row counts, duplicates, nulls, R2 revenue-inflation check, payment variance count.",
    "Status cells read OK when the difference is inside the tolerance (counts exact, money 0.01, ratios 1e-6).",
    "K15 (repeat rate) and K16 (RFM) are not recomputed here: they need customer_unique_id grouping, which is not practical with COUNTIFS on 99k rows. They are covered by the SQL and DAX reconciliation.",
    "Pivots: sheets P1_* to P6_* are built in Microsoft Excel by scripts/excel_pivots.py; Pivot_Checks compares each pivot with the KPI sheet and the saved results."]):
    readme.write(i, 0, line, wrap)

kpi.write_row(0, 0, ["KPI", "Name", "Excel", "Python", "Difference", "Tolerance", "Status"], hdr)
sc = lambda k, c: float(V[k][c].iloc[0])
rows = [
    ("K1", "Revenue", '=SUMIFS(' + O("F") + ',' + O("B") + ',"delivered")', sc("k1_total", "revenue"), 0.01),
    ("K2", "Orders", '=COUNTIFS(' + O("B") + ',"delivered")', sc("k2_total", "orders"), 0),
    ("K3", "AOV", "=C2/C3", sc("k3_total", "aov"), 1e-6),
    ("K8", "Avg delivery days", '=AVERAGEIFS(' + O("H") + ',' + O("B") + ',"delivered")', sc("k8_total", "avg_days"), 1e-6),
    ("K9", "On-time rate", '=COUNTIFS(' + O("B") + ',"delivered",' + O("I") + ',"<=0")/COUNTIFS(' + O("B") + ',"delivered",' + O("H") + ',"<>")', sc("k9_total", "ontime_rate"), 1e-6),
    ("K10", "Late rate", "=1-C6", sc("k10_total", "late_rate"), 1e-6),
    ("K11", "Avg delay days (late only)", '=AVERAGEIFS(' + O("I") + ',' + O("B") + ',"delivered",' + O("I") + ',">0")', sc("k11_total", "avg_delay_days"), 1e-6),
    ("K12", "Cancellation rate", '=COUNTIFS(' + O("B") + ',"canceled")/COUNTA(' + O("A") + ')', sc("k12_total", "cancel_rate"), 1e-6),
    ("K13", "Avg review score", "=AVERAGE(" + R("B") + ")", sc("k13_total", "avg_score"), 1e-6),
    ("K14", "Low-score share", '=COUNTIFS(' + R("B") + ',"<=2")/COUNT(' + R("B") + ')', sc("k14_total", "low_share"), 1e-6),
]
for i, (k, n, f, py, tol) in enumerate(rows, start=1):
    r = i + 1
    kpi.write(i, 0, k); kpi.write(i, 1, n); F(kpi, "C%d" % r, f, num6); kpi.write_number(i, 3, py, num6)
    F(kpi, "E%d" % r, "=C%d-D%d" % (r, r), num6); kpi.write_number(i, 5, tol); F(kpi, "G%d" % r, '=IF(ABS(E%d)<=F%d,"OK","CHECK")' % (r, r))
kpi.set_column(0, 6, 22)
kpi.conditional_format("G2:G20", {"type": "text", "criteria": "containing", "value": "OK", "format": ok_fmt})
kpi.conditional_format("G2:G20", {"type": "text", "criteria": "containing", "value": "CHECK", "format": bad_fmt})

mon.write_row(0, 0, ["year_month", "K1 revenue (Excel)", "K1 Python", "diff", "complete month", "K4 MoM (Excel)", "K4 Python", "diff"], hdr)
m1 = V["k1_monthly"].set_index("year_month").revenue
k4 = V["k4_monthly"].set_index("year_month").mom_growth
cm = set(t["dim_date"][t["dim_date"].is_complete_month].year_month)
for i, m in enumerate(m1.index, start=1):
    r = i + 1
    mon.write_string(i, 0, m)
    F(mon, "B%d" % r, '=SUMIFS(' + O("F") + ',' + O("B") + ',"delivered",' + O("C") + ',A%d)' % r, num2)
    mon.write_number(i, 2, float(m1[m]), num2)
    F(mon, "D%d" % r, "=B%d-C%d" % (r, r), num2)
    mon.write_boolean(i, 4, m in cm)
    if i > 1:
        F(mon, "F%d" % r, '=IF(AND(E%d,E%d),(B%d-B%d)/B%d,"")' % (r, r - 1, r, r - 1, r - 1), pct)
    if m in k4.index:
        mon.write_number(i, 6, float(k4[m]), pct)
        F(mon, "H%d" % r, "=F%d-G%d" % (r, r), num6)
mon.set_column(0, 7, 20)

for ws, df, col, keyname, rng_ in ((sta, V["k6_state"], "state", "state", O("D")), (cat, V["k5_category"], "category", "category", I("D"))):
    df = df.sort_values("revenue", ascending=False).reset_index(drop=True)
    ws.write_row(0, 0, [keyname, "K1 revenue (Excel)", "share (Excel)", "share Python", "diff"], hdr)
    n = len(df)
    for i, row in df.iterrows():
        r = i + 2
        ws.write_string(i + 1, 0, row[col])
        if ws is sta:
            F(ws, "B%d" % r, '=SUMIFS(' + O("F") + ',' + O("B") + ',"delivered",' + rng_ + ',A%d)' % r, num2)
        else:
            F(ws, "B%d" % r, '=SUMIFS(' + I("E") + ',' + I("B") + ',"delivered",' + rng_ + ',A%d)' % r, num2)
        F(ws, "C%d" % r, "=B%d/SUM($B$2:$B$%d)" % (r, n + 1), pct)
        ws.write_number(i + 1, 3, float(row.share), pct)
        F(ws, "E%d" % r, "=C%d-D%d" % (r, r), num6)
    ws.set_column(0, 4, 24)

sample = fo[(fo.order_status == "delivered") & (fo.item_count > 0)].order_id.sample(30, random_state=7).tolist() + ["zzz_missing_order_id"]
lk.write_row(0, 0, ["order_id", "items_price via XLOOKUP(Orders)", "SUMIFS(Items.price)", "diff", "status via XLOOKUP", "review score via XLOOKUP (if_not_found)", "check"], hdr)
for i, oid in enumerate(sample, start=1):
    r = i + 1
    lk.write_string(i, 0, oid)
    F(lk, "B%d" % r, '=XLOOKUP(A%d,%s,%s,"not found")' % (r, O("A"), O("F")))
    F(lk, "C%d" % r, '=SUMIFS(%s,%s,A%d)' % (I("E"), I("A"), r))
    F(lk, "D%d" % r, '=IF(ISNUMBER(B%d),B%d-C%d,"n/a")' % (r, r, r))
    F(lk, "E%d" % r, '=XLOOKUP(A%d,%s,%s,"not found")' % (r, O("A"), O("B")))
    F(lk, "F%d" % r, '=XLOOKUP(A%d,%s,%s,"no review")' % (r, R("A"), R("B")))
    F(lk, "G%d" % r, '=IF(B%d="not found","OK (missing id handled)",IF(ABS(D%d)<0.005,"OK","CHECK"))' % (r, r))
lk.set_column(0, 6, 34)

tl = pd.read_csv(RES / "p2_treatment_log.csv")
var_n = int(tl[tl.rule.str.startswith("Report payment vs price+freight variance")].rows_affected.iloc[0])
dc.write_row(0, 0, ["Check", "Excel", "Expected", "Tolerance", "Status", "Expected from"], hdr)
checks = [
    ("Orders rows", '=COUNTA(' + O("A") + ')', NO, 0, "data/processed/fact_orders.csv"),
    ("Items rows", '=COUNTA(' + I("A") + ')', NI, 0, "data/processed/fact_order_items.csv"),
    ("Reviews rows (one per order)", '=COUNTA(' + R("A") + ')', NR, 0, "data/processed/fact_reviews.csv"),
    ("Duplicate order_id in Orders (sorted, adjacent compare)", "=SUMPRODUCT(--(" + rg("Orders", "A", 3, lo) + "=" + rg("Orders", "A", 2, lo - 1) + "))", 0, 0, "primary key"),
    ("Delivered orders", '=COUNTIFS(' + O("B") + ',"delivered")', sc("k2_total", "orders"), 0, "K2"),
    ("Delivered orders with no delivery date", '=COUNTIFS(' + O("B") + ',"delivered",' + O("H") + ',"")', 8, 0, "reports/results/p1_delivery_anomalies.csv"),
    ("R2: item price of delivered orders (Items) equals K1", '=SUMIFS(' + I("E") + ',' + I("B") + ',"delivered")', sc("k1_total", "revenue"), 0.01, "K1"),
    ("Orders with items where payment differs from price+freight by >0.01", '=COUNTIFS(' + O("E") + ',">0",' + O("G") + ',">0.01")+COUNTIFS(' + O("E") + ',">0",' + O("G") + ',"<-0.01")', var_n, 0, "reports/results/p2_treatment_log.csv"),
    ("Review scores outside 1..5", '=COUNTIFS(' + R("B") + ',"<1")+COUNTIFS(' + R("B") + ',">5")', 0, 0, "valid range"),
    ("Negative item prices", '=COUNTIFS(' + I("E") + ',"<0")', 0, 0, "valid range"),
]
for i, (n, f, exp, tol, src) in enumerate(checks, start=1):
    r = i + 1
    dc.write(i, 0, n); F(dc, "B%d" % r, f, num2); dc.write_number(i, 2, float(exp), num2); dc.write_number(i, 3, tol)
    F(dc, "E%d" % r, '=IF(ABS(B%d-C%d)<=D%d,"OK","CHECK")' % (r, r, r)); dc.write(i, 5, src)
dc.set_column(0, 0, 62); dc.set_column(1, 5, 18)
wb.close()
print("wrote", OUT)
