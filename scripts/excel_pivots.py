"""Windows only: opens excel/olist_validation_kpi.xlsx in Microsoft Excel (COM), adds the six pivots from
excel/pivot_and_power_query_guide.md plus a live Pivot_Checks sheet, runs a full recalculation, checks every
status cell and saves. Writes reports/results/excel_verification.json. Run after scripts/build_excel.py."""
import json
import sys
import time

import pandas as pd
import win32com.client as win32  # pywin32: drives the real Excel engine, so formulas are verified by Excel itself

from common import RES, ROOT

XL = ROOT / "excel" / "olist_validation_kpi.xlsx"
ROWF, COLF, PAGEF = 1, 2, 3
SUM, COUNT, AVG = -4157, -4112, -4106
PCT_COL, PCT_ROW, PCT_TOT = 7, 6, 8
STATUS_SHEETS = ("KPI", "Lookup_Check", "Data_Checks", "Pivot_Checks")


def used(ws):
    v = ws.UsedRange.Value
    return [list(r) for r in v] if isinstance(v, tuple) else [[v]]


def add_pivot(wb, cache, name, title, rows, values, page=None, cols=None, sort_by=None):
    ws = wb.Worksheets.Add(None, wb.Worksheets(wb.Worksheets.Count))
    ws.Name = name
    ws.Range("A1").Value = title
    ws.Range("A1").Font.Bold = True
    pt = cache.CreatePivotTable(ws.Range("A4"), name)
    pt.ManualUpdate = True
    for f in rows:
        pt.PivotFields(f).Orientation = ROWF
    for f in cols or []:
        pt.PivotFields(f).Orientation = COLF
    for field, caption, func, calc, fmt in values:
        df = pt.AddDataField(pt.PivotFields(field), caption, func)
        if calc:
            df.Calculation = calc
        df.NumberFormat = fmt
    if page:
        pf = pt.PivotFields(page[0])
        pf.Orientation = PAGEF
        pf.CurrentPage = page[1]
    pt.ManualUpdate = False
    if sort_by:
        pt.PivotFields(rows[0]).AutoSort(2, sort_by)
    ws.Columns.AutoFit()
    return ws


def checks_sheet(wb, wsk):
    ws = wb.Worksheets.Add(None, wb.Worksheets(wb.Worksheets.Count))
    ws.Name = "Pivot_Checks"
    hdr = ["Check", "Pivot value", "Expected", "Tolerance", "Status", "Expected from"]
    rows = []
    P = lambda sheet, field, *items: "GETPIVOTDATA(\"%s\",'%s'!$A$4%s)" % (field, sheet, "".join(',"%s",%s' % (a, b) for a, b in items))

    rows.append(("P1 delivered revenue = K1", "=" + P("P1_Revenue_Status", "Revenue (BRL)"), "=KPI!C2", 0.01, "KPI sheet K1"))

    cat = wsk["Category"]
    for i, r in enumerate(cat[1:], start=2):
        rows.append(("P2 share: " + str(r[0]), "=" + P("P2_Revenue_Category", "Share of revenue", ("product_category_english", "Category!A%d" % i)), "=Category!C%d" % i, 1e-9, "Category sheet"))

    sta = wsk["State"]
    for i, r in enumerate(sta[1:], start=2):
        rows.append(("P3 revenue: " + str(r[0]), "=" + P("P3_State", "Revenue (BRL)", ("customer_state", "State!A%d" % i)), "=State!B%d" % i, 0.01, "State sheet K1"))
    rows.append(("P3 delivered orders = K2", "=" + P("P3_State", "Orders"), "=KPI!C3", 0, "KPI sheet K2"))

    for r in pd.read_csv(RES / "eda_late_by_state.csv").itertuples():
        rows.append(("P4 late rate: " + r.state, "=" + P("P4_Late_State", "Late rate", ("customer_state", '"%s"' % r.state)), r.late_rate, 1e-9, "reports/results/eda_late_by_state.csv"))
    rows.append(("P4 overall late rate = K10", "=" + P("P4_Late_State", "Late rate"), "=KPI!C7", 1e-9, "KPI sheet K10"))

    for r in pd.read_csv(RES / "eda_score_distribution.csv").itertuples():
        rows.append(("P5 reviews with score %d" % r.review_score, "=" + P("P5_Score_Dist", "Reviews", ("review_score", r.review_score)), r.reviews, 0, "reports/results/eda_score_distribution.csv"))

    for r in pd.read_csv(RES / "p1_monthly_orders.csv").itertuples():
        rows.append(("P6 all orders " + r.month, "=" + P("P6_Cancel_Month", "Orders", ("year_month", '"%s"' % r.month)), r.all_orders, 0, "reports/results/p1_monthly_orders.csv"))
    rows.append(("P6 cancellation rate = K12", "=" + P("P6_Cancel_Month", "Orders", ("order_status", '"canceled"')) + "/" + P("P6_Cancel_Month", "Orders"), "=KPI!C9", 1e-9, "KPI sheet K12"))

    data = [hdr] + [[c, f, e, t, '=IF(ISNUMBER(B{0}),IF(ABS(B{0}-C{0})<=D{0},"OK","CHECK"),"CHECK")'.format(i + 2), s]
                    for i, (c, f, e, t, s) in enumerate(rows)]
    ws.Range(ws.Cells(1, 1), ws.Cells(len(data), 6)).Formula = data
    ws.Range("A1:F1").Font.Bold = True
    ws.Range("A1:F1").Interior.Color = 0xF5E6DC
    ws.Range("B:C").NumberFormat = "#,##0.000000"
    ws.Columns.AutoFit()
    return len(rows)


def main():
    t0 = time.time()
    xl = win32.DispatchEx("Excel.Application")
    xl.Visible = False
    xl.DisplayAlerts = False
    xl.ScreenUpdating = False
    try:
        wb = xl.Workbooks.Open(str(XL))
        wsk = {n: used(wb.Worksheets(n)) for n in ("Category", "State")}
        counts = {n: wb.Worksheets(n).UsedRange.Rows.Count for n in ("Orders", "Items", "Reviews")}
        caches = {n: wb.PivotCaches().Create(1, "'%s'!R1C1:R%dC%d" % (n, counts[n], wb.Worksheets(n).UsedRange.Columns.Count), 6)
                  for n in counts}
        add_pivot(wb, caches["Items"], "P1_Revenue_Status", "Revenue by order status (BRL, delivered orders) = K1",
                  ["order_status"], [("price", "Revenue (BRL)", SUM, None, "#,##0.00")], page=("order_status", "delivered"))
        add_pivot(wb, caches["Items"], "P2_Revenue_Category", "Revenue share by category (delivered orders) = K5",
                  ["product_category_english"], [("price", "Revenue (BRL)", SUM, None, "#,##0.00"), ("price", "Share of revenue", SUM, PCT_COL, "0.00%")],
                  page=("order_status", "delivered"), sort_by="Revenue (BRL)")
        add_pivot(wb, caches["Orders"], "P3_State", "Orders and revenue by state (delivered orders) = K1, K2, K6",
                  ["customer_state"], [("order_id", "Orders", COUNT, None, "#,##0"), ("items_price", "Revenue (BRL)", SUM, None, "#,##0.00")],
                  page=("order_status", "delivered"), sort_by="Revenue (BRL)")
        add_pivot(wb, caches["Orders"], "P4_Late_State", "Late rate by state (delivered orders with a delivery date) = K10",
                  ["customer_state"], [("is_late", "Late rate", AVG, None, "0.0%"), ("is_late", "Timed orders", COUNT, None, "#,##0")],
                  page=("order_status", "delivered"), sort_by="Late rate")
        add_pivot(wb, caches["Reviews"], "P5_Score_Dist", "Review score distribution (one review per order) = K13, K14",
                  ["review_score"], [("order_id", "Reviews", COUNT, None, "#,##0"), ("order_id", "Share", COUNT, PCT_TOT, "0.0%")])
        add_pivot(wb, caches["Orders"], "P6_Cancel_Month", "Orders by month and status, % of month (all orders) = K12",
                  ["year_month"], [("order_id", "Orders", COUNT, None, "#,##0"), ("order_id", "Share of month", COUNT, PCT_ROW, "0.0%")],
                  cols=["order_status"])
        n_checks = checks_sheet(wb, wsk)
        xl.CalculateFullRebuild()

        statuses, bad = 0, []
        for name in STATUS_SHEETS:
            v = used(wb.Worksheets(name))
            hdrs = [str(h).lower() for h in v[0]]
            idx = [i for i, h in enumerate(hdrs) if h == "status" or (name == "Lookup_Check" and h == "check")]
            for r_i, row in enumerate(v[1:], start=2):
                for i in idx:
                    statuses += 1
                    if row[i] is None or not str(row[i]).startswith("OK"):
                        bad.append((name, r_i, row[0], row[i]))
        maxdiff = {}
        for name, col in (("Monthly", 4), ("State", 5), ("Category", 5), ("KPI", 5)):
            vals = [r[col - 1] for r in used(wb.Worksheets(name))[1:]]
            maxdiff[name] = max(abs(x) for x in vals if isinstance(x, float))
        wb.Worksheets("README").Activate()
        wb.Save()
        wb.Close(False)
    finally:
        xl.Quit()
    summary = {"status_cells": statuses, "not_ok": len(bad), "pivot_checks": n_checks, "max_abs_diff": maxdiff, "bad": bad[:20],
               "engine": "Microsoft Excel %s via COM, CalculateFullRebuild" % "16", "seconds": round(time.time() - t0, 1)}
    (RES / "excel_verification.json").write_text(json.dumps(summary, indent=2, default=str))
    print(json.dumps(summary, indent=2, default=str))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
