"""Generates the Power BI project powerbi/OlistAnalytics.pbip (TMDL semantic model + PBIR report) from
powerbi/data/*.csv, powerbi/dax_measures.dax and powerbi/check_page_expected_values.csv.
Written by hand (no library writes TMDL + PBIR from a spec); files are validated by scripts/validate_pbip.py."""
import json
import os
import re
import shutil
import subprocess
import uuid
from pathlib import Path

import pandas as pd

from common import RES, ROOT

PB = ROOT / "powerbi"
DATA = PB / "data"
NAME = "OlistAnalytics"
SM = PB / f"{NAME}.SemanticModel"
RP = PB / f"{NAME}.Report"
def _pbi_bin():
    """Power BI Desktop install folder (Store or MSI build); None off Windows."""
    if os.name != "nt":
        return None
    out = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-AppxPackage Microsoft.MicrosoftPowerBIDesktop).InstallLocation"],
                         capture_output=True, text=True).stdout.strip()
    return Path(out or r"C:\Program Files\Microsoft Power BI Desktop")


PBI_BIN = _pbi_bin()
NS = uuid.UUID("6f1c2f8e-1d2a-4c55-9a43-0e9f3b6f7a10")
tag = lambda s: str(uuid.uuid5(NS, s))
q = lambda n: n if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", n) else "'" + n.replace("'", "''") + "'"
T1, T2, T3 = "\t", "\t\t", "\t\t\t"

TABLES = ["fact_orders", "fact_order_items", "fact_payments", "fact_reviews", "dim_customer", "dim_seller",
          "dim_product", "dim_date", "dim_geography", "rfm_customer", "new_vs_repeat", "check_expected"]
DATE_COLS = {"date", "month_start"}
HIDDEN = {"order_id", "customer_id", "product_id", "purchase_date_key", "delivered_date_key", "estimated_date_key",
          "date_key", "review_id", "customer_unique_id", "customer_zip_code_prefix", "seller_zip_code_prefix", "zip_code_prefix"}
HIDDEN_BY_TABLE = {"fact_order_items": {"seller_id"}, "check_expected": {"check_id", "tolerance"}}
RELS = [  # (many table, column, one table, column, active)
    ("fact_orders", "purchase_date_key", "dim_date", "date_key", True),
    ("fact_orders", "delivered_date_key", "dim_date", "date_key", False),
    ("fact_orders", "estimated_date_key", "dim_date", "date_key", False),
    ("fact_orders", "customer_id", "dim_customer", "customer_id", True),
    ("fact_order_items", "order_id", "fact_orders", "order_id", True),
    ("fact_payments", "order_id", "fact_orders", "order_id", True),
    ("fact_reviews", "order_id", "fact_orders", "order_id", True),
    ("fact_order_items", "product_id", "dim_product", "product_id", True),
    ("fact_order_items", "seller_id", "dim_seller", "seller_id", True),
    ("dim_customer", "customer_zip_code_prefix", "dim_geography", "zip_code_prefix", True),
    ("dim_seller", "seller_zip_code_prefix", "dim_geography", "zip_code_prefix", False),
    ("dim_customer", "customer_unique_id", "rfm_customer", "customer_unique_id", True),
]


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def wjson(path, obj):
    write(path, json.dumps(obj, indent=2) + "\n")


# ---------------- helper CSVs ----------------
def helper_csvs():
    shutil.copyfile(RES / "sql_new_vs_repeat_by_month.csv", DATA / "new_vs_repeat.csv")
    ce = pd.read_csv(PB / "check_page_expected_values.csv")
    ce.insert(0, "check_id", range(1, len(ce) + 1))
    counts = ce.measure.str.contains("Orders|Reviews|Customers [12]|Segment Customers") & ~ce.measure.str.contains("Rate|Share")
    money = ce.measure.isin(["K1 Revenue"])
    ce["tolerance"] = [0.0 if c else (0.01 if m else 1e-6) for c, m in zip(counts, money)]
    # report-only helper measures, checked against saved analysis results (full precision)
    rd = lambda f: pd.read_csv(RES / f)
    mom = rd("eda_mom_growth.csv").set_index("year_month").iloc[:, -1]
    low = rd("eda_lowest_scoring_categories_min200.csv").iloc[0]
    late = rd("eda_late_by_seller_top15_by_count.csv").iloc[0]
    top = rd("eda_category_share.csv").iloc[0]
    ont = rd("eda_ontime_by_month.csv").set_index("year_month").ontime_rate
    extra = [("K4 MoM Growth Latest", "none", float(mom["2018-08"]), 1e-9),
             ("K1 Revenue Top 10 Category", "product_category_english = " + top.category, float(top.revenue), 0.01),
             ("K17 Lowest Score Category", "product_category_english = " + low.category, float(low.avg_score), 1e-9),
             ("Seller Late Orders 50+", "seller_id = " + late.seller_id, float(late.late_orders), 0),
             ("K9 On-Time Rate Trend", "year_month = 2018-05", float(ont["2018-05"]), 1e-9)]
    ex = pd.DataFrame(extra, columns=["measure", "filter_context", "expected_value", "tolerance"])
    ex.insert(0, "check_id", range(len(ce) + 1, len(ce) + 1 + len(ex)))
    ce = pd.concat([ce, ex], ignore_index=True)
    ce.to_csv(DATA / "check_expected.csv", index=False)
    return ce


# ---------------- DAX parsing ----------------
def parse_dax():
    text = (PB / "dax_measures.dax").read_text(encoding="utf-8")
    measures, calc_cols, cur, folder = [], [], None, "Measures"
    for line in text.splitlines():
        m = re.match(r"^// -+ (.+?) -+$", line)
        if m:
            folder = m.group(1)
            cur = None
            continue
        cc = re.match(r"^// (\w+)\[(.+?)\] =\s*$", line)
        if cc:
            cur = {"table": cc.group(1), "name": cc.group(2), "expr": []}
            calc_cols.append(cur)
            continue
        if line.startswith("//"):
            if cur is not None and cur.get("table") and line.startswith("//     "):
                cur["expr"].append(line[7:])
            continue
        mm = re.match(r"^(?!VAR\b|RETURN\b)([A-Za-z][\w +\-]*?) =(?:\s(.*))?$", line)
        if mm:
            cur = {"name": mm.group(1), "expr": [mm.group(2)] if mm.group(2) else [], "folder": folder}
            measures.append(cur)
        elif cur is not None and "folder" in cur and line.strip():
            cur["expr"].append(line)
    return measures, calc_cols


def fmt_for(name):
    n = name.lower()
    if "revenue" in n and "share" not in n and "rank" not in n:
        return "R$ #,0"
    if n in ("k3 aov",):
        return "R$ #,0.00"
    if any(w in n for w in ("rate", "share", "growth")):
        return "0.0%"
    if "score" in n:
        return "0.00"
    if "days" in n:
        return "0.0"
    return "#,0"


def check_measures(ce):
    flt = {"customer_state": "dim_customer[customer_state]", "year_month": "dim_date[year_month]",
           "product_category_english": "dim_product[product_category_english]", "seller_id": "dim_seller[seller_id]",
           "segment": "rfm_customer[segment]"}
    arms = []
    for r in ce.itertuples():
        args = ["REMOVEFILTERS ()"]
        if r.filter_context != "none":
            col, val = [s.strip() for s in r.filter_context.split("=", 1)]
            args.append('%s = "%s"' % (flt[col], val))
        arms.append("    %d, CALCULATE ( [%s], %s )" % (r.check_id, r.measure, ", ".join(args)))
    actual = "VAR checkId = SELECTEDVALUE ( check_expected[check_id] )\nRETURN\n  SWITCH (\n    checkId,\n" + ",\n".join(arms) + "\n  )"
    return [
        {"name": "Check Actual", "expr": actual.splitlines(), "folder": "Check page", "fmt": "0.000000"},
        {"name": "Check Expected", "expr": ["SELECTEDVALUE ( check_expected[expected_value] )"], "folder": "Check page", "fmt": "0.000000"},
        {"name": "Check Difference", "expr": ["[Check Actual] - [Check Expected]"], "folder": "Check page", "fmt": "0.000000"},
        {"name": "Check Status", "expr": ['IF ( ISBLANK ( [Check Actual] ), "MISSING", IF ( ABS ( [Check Difference] ) <= SELECTEDVALUE ( check_expected[tolerance] ) + 1E-9, "OK", "CHECK" ) )'],
         "folder": "Check page", "fmt": None},
        {"name": "Checks Not OK", "expr": ['COUNTROWS ( FILTER ( VALUES ( check_expected[check_id] ), [Check Status] <> "OK" ) ) + 0'], "folder": "Check page", "fmt": "#,0"},
    ]


# ---------------- TMDL ----------------
def col_type(table, col, s):
    if "zip" in col or (col.endswith("_id") and s.dtype.kind not in "if"):
        return "string", "type text"
    if col in DATE_COLS:
        return "dateTime", "type date"
    if col.endswith("_ts") or col == "last_purchase":
        return "dateTime", "type datetime"
    if col.endswith("_key") or s.dtype.kind == "i":
        return "int64", "Int64.Type"
    if s.dtype.kind == "f":
        return "double", "type number"
    if s.dtype.kind == "b" or set(s.dropna().astype(str).unique()) <= {"True", "False"} and s.notna().any():
        return "boolean", "type logical"
    return "string", "type text"


def expr_block(lines, indent):
    return "\n".join(indent + l.rstrip() for l in lines)


def table_tmdl(table, extra_cols=(), measures=()):
    df = pd.read_csv(DATA / f"{table}.csv", nrows=5000, low_memory=False)
    out = [f"table {q(table)}", f"{T1}lineageTag: {tag(table)}", ""]
    if table == "dim_date":
        out.insert(1, f"{T1}dataCategory: Time")
    for m in measures:
        lines = m["expr"]
        if len(lines) == 1:
            out.append(f"{T1}measure {q(m['name'])} = {lines[0].strip()}")
        else:
            out.append(f"{T1}measure {q(m['name'])} =")
            out.append(expr_block(lines, T3))
        if m.get("fmt", fmt_for(m["name"])):
            out.append(f"{T2}formatString: {m.get('fmt', fmt_for(m['name']))}")
        out.append(f"{T2}displayFolder: {m['folder']}")
        out.append(f"{T2}lineageTag: {tag(table + '/m/' + m['name'])}")
        out.append("")
    types = []
    for c in df.columns:
        dt, mt = col_type(table, c, df[c])
        types.append((c, mt))
        out.append(f"{T1}column {q(c)}")
        out.append(f"{T2}dataType: {dt}")
        out.append(f"{T2}summarizeBy: none")

        if c in DATE_COLS:
            out.append(f"{T2}formatString: yyyy-mm-dd")
        if table == "dim_date" and c == "date":
            out.append(f"{T2}isKey")
        if table == "dim_date" and c == "month_name":
            out.append(f"{T2}sortByColumn: month")
        if c in HIDDEN or c in HIDDEN_BY_TABLE.get(table, ()):
            out.append(f"{T2}isHidden")
        out.append(f"{T2}sourceColumn: {c}")
        out.append(f"{T2}lineageTag: {tag(table + '/' + c)}")
        out.append("")
    for cc in extra_cols:
        out.append(f"{T1}column {q(cc['name'])} =")
        out.append(expr_block(cc["expr"], T3))
        out.append(f"{T2}summarizeBy: none")
        out.append(f"{T2}lineageTag: {tag(table + '/cc/' + cc['name'])}")
        out.append("")
    tr = ", ".join('{"%s", %s}' % (c, t) for c, t in types)
    out += [f"{T1}partition {q(table)} = m", f"{T2}mode: import", f"{T2}source =",
            f"{T3}let",
            f'{T3}    Source = Csv.Document(File.Contents(DataFolder & "{table}.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
            f"{T3}    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),",
            f'{T3}    Typed = Table.TransformColumnTypes(Promoted, {{{tr}}}, "en-US")',
            f"{T3}in", f"{T3}    Typed", "", f"{T1}annotation PBI_ResultType = Table", ""]
    return "\n".join(out)


def measures_table(measures):
    out = ["table _Measures", f"{T1}lineageTag: {tag('_Measures')}", ""]
    for m in measures:
        lines = m["expr"]
        if len(lines) == 1:
            out.append(f"{T1}measure {q(m['name'])} = {lines[0].strip()}")
        else:
            out.append(f"{T1}measure {q(m['name'])} =")
            out.append(expr_block(lines, T3))
        f = m["fmt"] if "fmt" in m else fmt_for(m["name"])
        if f:
            out.append(f"{T2}formatString: {f}")
        out.append(f"{T2}displayFolder: {m['folder']}")
        out.append(f"{T2}lineageTag: {tag('_Measures/' + m['name'])}")
        out.append("")
    out += [f"{T1}column Value", f"{T2}dataType: string", f"{T2}isHidden", f"{T2}summarizeBy: none", f"{T2}sourceColumn: Value",
            f"{T2}lineageTag: {tag('_Measures/Value')}", "",
            f"{T1}partition _Measures = m", f"{T2}mode: import", f"{T2}source =",
            f"{T3}let", f"{T3}    Source = #table(type table [Value = text], {{}})", f"{T3}in", f"{T3}    Source", "",
            f"{T1}annotation PBI_ResultType = Table", ""]
    return "\n".join(out)


def build_model(ce):
    if SM.exists():
        shutil.rmtree(SM / "definition", ignore_errors=True)
    measures, calc_cols = parse_dax()
    measures += check_measures(ce)
    d = SM / "definition"
    write(d / "database.tmdl", "database\n\tcompatibilityLevel: 1567\n\n")
    refs = "\n".join(f"ref table {q(t)}" for t in ["_Measures"] + TABLES)
    write(d / "model.tmdl", "\n".join([
        "model Model", f"{T1}culture: en-US", f"{T1}defaultPowerBIDataSourceVersion: powerBI_V3", f"{T1}discourageImplicitMeasures",
        f"{T1}sourceQueryCulture: en-US", f"{T1}dataAccessOptions", f"{T2}legacyRedirects", f"{T2}returnErrorValuesAsNull", "",
        "annotation PBI_ProTooling = [\"DevMode\"]", "", "annotation __PBI_TimeIntelligenceEnabled = 0", "",
        "annotation PBI_QueryOrder = [\"DataFolder\"," + ",".join('"%s"' % t for t in ["_Measures"] + TABLES) + "]", "",
        refs, "", "ref cultureInfo en-US", ""]))
    write(d / "cultures" / "en-US.tmdl", 'cultureInfo en-US\n\n\tlinguisticMetadata =\n\t\t\t{\n\t\t\t  "Version": "1.0.0",\n\t\t\t  "Language": "en-US"\n\t\t\t}\n\t\tcontentType: json\n\n')
    folder = str(DATA.resolve()) + "\\"
    write(d / "expressions.tmdl", "\n".join([
        f'expression DataFolder = "{folder}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]',
        f"{T1}lineageTag: {tag('DataFolder')}", "", f"{T1}annotation PBI_ResultType = Text", ""]))
    write(d / "tables" / "_Measures.tmdl", measures_table(measures))
    for t in TABLES:
        write(d / "tables" / f"{t}.tmdl", table_tmdl(t, [c for c in calc_cols if c["table"] == t]))
    rel = []
    for mt, mc, ot, oc, active in RELS:
        rel += [f"relationship {tag('rel/' + mt + mc + ot)}"]
        if not active:
            rel += [f"{T1}isActive: false"]
        rel += [f"{T1}fromColumn: {q(mt)}.{q(mc)}", f"{T1}toColumn: {q(ot)}.{q(oc)}", ""]
    write(d / "relationships.tmdl", "\n".join(rel))
    wjson(SM / "definition.pbism", {"version": "4.0", "settings": {}})
    wjson(SM / ".platform", {"$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
                             "metadata": {"type": "SemanticModel", "displayName": NAME}, "config": {"version": "2.0", "logicalId": tag("sm")}})
    return measures


# ---------------- PBIR report ----------------
SCH = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/"
VC_SCHEMA = SCH + "visualContainer/2.9.0/schema.json"
lit = lambda v: {"expr": {"Literal": {"Value": v}}}
s_lit = lambda s: lit("'" + s.replace("'", "''") + "'")
M = lambda name: {"Measure": {"Expression": {"SourceRef": {"Entity": "_Measures"}}, "Property": name}}
C = lambda t, c: {"Column": {"Expression": {"SourceRef": {"Entity": t}}, "Property": c}}


DISPLAY = {"K13 Avg Score On-Time": "On-time", "K13 Avg Score Late": "Late", "New Customer Orders": "New customers",
           "Repeat Customer Orders": "Repeat customers"}  # legend labels without internal KPI codes


def proj(field, active=False):
    k = "Measure" if "Measure" in field else "Column"
    ent, prop = field[k]["Expression"]["SourceRef"]["Entity"], field[k]["Property"]
    p = {"field": field, "queryRef": f"{ent}.{prop}", "nativeQueryRef": prop}
    if prop in DISPLAY:
        p["displayName"] = DISPLAY[prop]
    if active:
        p["active"] = True
    return p


class Page:
    def __init__(self, key, title, hidden=False):
        self.key, self.title, self.hidden, self.visuals, self.no_filter = key, title, hidden, [], []

    def add(self, vid, vtype, pos, roles=None, title=None, objects=None, sort=None, sync=None, alt=None, title_size=None):
        x, y, w, h = pos
        v = {"$schema": VC_SCHEMA, "name": vid,
             "position": {"x": x, "y": y, "z": len(self.visuals) * 1000, "height": h, "width": w, "tabOrder": len(self.visuals) * 1000},
             "visual": {"visualType": vtype}}
        if roles:
            qs = {role: {"projections": [proj(f, active=(role in ("Category", "Rows") and i == 0)) for i, f in enumerate(fields)]}
                  for role, fields in roles.items()}
            v["visual"]["query"] = {"queryState": qs}
            if sort:
                field, direction = sort
                v["visual"]["query"]["sortDefinition"] = {"sort": [{"field": field, "direction": direction}], "isDefaultSort": False}
        if objects:
            v["visual"]["objects"] = objects
        vco = {}
        if title:
            vco["title"] = [{"properties": {"show": lit("true"), "text": s_lit(title), **({"fontSize": lit(title_size)} if title_size else {})}}]
        vco["subTitle"] = [{"properties": {"show": lit("false")}}]
        vco["general"] = [{"properties": {"altText": s_lit(alt or title or vid)}}]
        v["visual"]["visualContainerObjects"] = vco
        if sync:
            v["visual"]["syncGroup"] = {"groupName": sync, "fieldChanges": True, "filterChanges": True}
        self.visuals.append(v)
        return vid

    def card(self, vid, measure, pos, title=None):
        return self.add(vid, "card", pos, {"Values": [M(measure)]}, title=title or measure,
                        objects={"labels": [{"properties": {"fontSize": lit("18D")}}], "categoryLabels": [{"properties": {"show": lit("false")}}]}, title_size="10D")

    def text(self, vid, text, pos, size="16pt"):
        v = {"$schema": VC_SCHEMA, "name": vid, "position": {"x": pos[0], "y": pos[1], "z": len(self.visuals) * 1000, "height": pos[3], "width": pos[2], "tabOrder": len(self.visuals) * 1000},
             "visual": {"visualType": "textbox", "objects": {"general": [{"properties": {"paragraphs": [{"textRuns": [{"value": text, "textStyle": {"fontWeight": "bold", "fontSize": size}}]}]}}]},
                        "visualContainerObjects": {"general": [{"properties": {"altText": s_lit(text)}}]}}}
        self.visuals.append(v)

    def slicers(self):
        self.add("slicerMonth", "slicer", (700, 0, 280, 62), {"Values": [C("dim_date", "year_month")]}, title="Purchase month",
                 objects={"data": [{"properties": {"mode": s_lit("Dropdown")}}], "header": [{"properties": {"show": lit("false")}}]}, sync="year_month",
                 title_size="9D")
        self.add("slicerState", "slicer", (990, 0, 270, 62), {"Values": [C("dim_customer", "customer_state")]}, title="Customer state",
                 objects={"data": [{"properties": {"mode": s_lit("Dropdown")}}], "header": [{"properties": {"show": lit("false")}}]}, sync="customer_state",
                 title_size="9D")

    def cards(self, measures):
        w, gap = 196, 12
        for i, m in enumerate(measures):
            self.card(f"card{i + 1}", m[0], (20 + i * (w + gap), 66, w, 86), title=m[1])


ROW2, ROW3 = (162, 260), (432, 278)


def page_exec():
    p = Page("p1_exec", "Executive Overview")
    p.text("title", "Executive Overview", (20, 10, 600, 44))
    p.slicers()
    p.cards([("K1 Revenue", "Revenue (BRL)"), ("K2 Orders", "Delivered orders"), ("K3 AOV", "Average order value"),
             ("K4 MoM Growth Latest", "MoM growth, latest month"), ("K13 Avg Review Score", "Avg review score"), ("K9 On-Time Rate", "On-time rate")])
    p.add("revMonth", "lineChart", (20, ROW2[0], 620, ROW2[1]), {"Category": [C("dim_date", "year_month")], "Y": [M("K1 Revenue Trend")]}, "Monthly revenue (BRL, delivered orders, complete months)")
    p.add("ordMonth", "clusteredColumnChart", (660, ROW2[0], 600, ROW2[1]), {"Category": [C("dim_date", "year_month")], "Y": [M("K2 Orders Trend")]}, "Monthly delivered orders (complete months)")
    p.add("topCat", "clusteredBarChart", (20, ROW3[0], 420, ROW3[1]), {"Category": [C("dim_product", "product_category_english")], "Y": [M("K1 Revenue Top 10 Category")], "Tooltips": [M("K5 Category Share")]},
          "Top 10 categories by revenue (BRL, delivered)", sort=(M("K1 Revenue Top 10 Category"), "Descending"))
    p.add("revState", "clusteredBarChart", (460, ROW3[0], 380, ROW3[1]), {"Category": [C("dim_customer", "customer_state")], "Y": [M("K1 Revenue")], "Tooltips": [M("K6 Region Share")]},
          "Revenue by customer state (BRL, delivered)", sort=(M("K1 Revenue"), "Descending"))
    p.card("top10Share", "K7 Top10 Share", (860, ROW3[0], 400, 86), title="Top 10 sellers' share of revenue")
    p.add("sellerCurve", "lineChart", (860, ROW3[0] + 94, 400, ROW3[1] - 94), {"Category": [C("dim_seller", "Revenue Rank")], "Y": [M("K7 Cumulative Share")]},
          "Seller concentration: cumulative revenue share by seller rank")
    return p


def page_ops():
    p = Page("p2_ops", "Operations and Delivery")
    p.text("title", "Operations and Delivery", (20, 10, 600, 44))
    p.slicers()
    p.cards([("K8 Avg Delivery Days", "Avg delivery days"), ("K9 On-Time Rate", "On-time rate"), ("K10 Late Rate", "Late rate"),
             ("K11 Avg Delay Days", "Avg delay when late (days)"), ("K12 Cancellation Rate", "Cancellation rate"), ("K2 Orders", "Delivered orders")])
    p.add("ontimeMonth", "lineChart", (20, ROW2[0], 620, ROW2[1]), {"Category": [C("dim_date", "year_month")], "Y": [M("K9 On-Time Rate Trend")]}, "On-time rate by purchase month (delivered, complete months)")
    p.add("deliveryHist", "clusteredColumnChart", (660, ROW2[0], 600, ROW2[1]), {"Category": [C("fact_orders", "Delivery Days Bin")], "Y": [M("Timed Orders")]},
          "Delivery time distribution (2-day bins, under 60 days)", sort=(C("fact_orders", "Delivery Days Bin"), "Ascending"))
    p.add("lateState", "clusteredBarChart", (20, ROW3[0], 400, ROW3[1]), {"Category": [C("dim_customer", "customer_state")], "Y": [M("K10 Late Rate")]},
          "Late share by customer state (delivered orders)", sort=(M("K10 Late Rate"), "Descending"),
          objects={"dataPoint": [{"properties": {"fill": {"solid": {"color": lit("'#C0392B'")}}}}]})
    p.add("lateSellers", "tableEx", (440, ROW3[0], 440, ROW3[1]), {"Values": [C("dim_seller", "seller_id"), M("Seller Late Orders 50+"), M("Seller Timed Orders 50+"), M("Seller Late Rate 50+")]},
          "Sellers with most late orders (50+ timed orders)", sort=(M("Seller Late Orders 50+"), "Descending"))
    p.add("sellerCard", "tableEx", (900, ROW3[0], 360, ROW3[1]),
          {"Values": [C("dim_seller", "seller_id"), C("dim_seller", "seller_state"), M("Seller Orders"), M("Seller Cancellation Rate"), M("Seller Avg Delay Days")]},
          "Seller scorecard", sort=(M("Seller Orders"), "Descending"))
    return p


def page_cx():
    p = Page("p3_cx", "Customer Experience")
    p.text("title", "Customer Experience", (20, 10, 600, 44))
    p.slicers()
    p.cards([("K13 Avg Review Score", "Avg review score"), ("K14 Low-Score Share", "Low-score share (1-2)"), ("K15 Repeat Rate", "Repeat rate"),
             ("K13 Reviews", "Reviews"), ("K15 Customers 1+", "Buying customers"), ("K15 Customers 2+", "Repeat customers")])
    p.add("scoreDist", "clusteredColumnChart", (20, ROW2[0], 300, ROW2[1]), {"Category": [C("fact_reviews", "review_score")], "Y": [M("K14 Score Share")]}, "Review score distribution",
          sort=(C("fact_reviews", "review_score"), "Ascending"))
    p.add("scoreOutcome", "clusteredColumnChart", (340, ROW2[0], 300, ROW2[1]), {"Y": [M("K13 Avg Score On-Time"), M("K13 Avg Score Late")]}, "Avg score: on-time (green) vs late (red)",
          objects={"dataPoint": [{"properties": {"fill": {"solid": {"color": lit("'#2E8B57'")}}}, "selector": {"metadata": "_Measures.K13 Avg Score On-Time"}},
                                 {"properties": {"fill": {"solid": {"color": lit("'#C0392B'")}}}, "selector": {"metadata": "_Measures.K13 Avg Score Late"}}],
                   "labels": [{"properties": {"show": lit("true")}}]})
    p.add("scoreState", "clusteredBarChart", (660, ROW2[0], 300, ROW2[1]), {"Category": [C("dim_customer", "customer_state")], "Y": [M("K13 Avg Review Score")], "Tooltips": [M("K13 Reviews")]},
          "Avg review score by customer state", sort=(M("K13 Avg Review Score"), "Ascending"),
          objects={"valueAxis": [{"properties": {"start": lit("3D")}}]})
    p.add("rfmSize", "clusteredBarChart", (980, ROW2[0], 280, ROW2[1]), {"Category": [C("rfm_customer", "segment")], "Y": [M("K16 Segment Customers")]},
          "RFM segment sizes (all customers, ignores slicers)", sort=(M("K16 Segment Customers"), "Descending"))
    p.add("rfmHeat", "pivotTable", (20, ROW3[0], 300, ROW3[1]), {"Rows": [C("rfm_customer", "r_score")], "Columns": [C("rfm_customer", "f_bucket")], "Values": [M("K16 Segment Customers")]},
          "Customers by recency (rows) and frequency", sort=(C("rfm_customer", "r_score"), "Descending"),
          objects={"values": [{"properties": {"backColor": {"solid": {"color": {"expr": {"FillRule": {
              "Input": M("K16 Segment Customers"),
              "FillRule": {"linearGradient2": {"min": {"color": {"Literal": {"Value": "'#FFFFFF'"}}}, "max": {"color": {"Literal": {"Value": "'#3B6FB6'"}}},
                                               "nullColoringStrategy": {"strategy": {"Literal": {"Value": "'asZero'"}}}}}}}}}}},
              "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": "_Measures.K16 Segment Customers"}}]})
    p.add("newRepeat", "columnChart", (340, ROW3[0], 300, ROW3[1]), {"Category": [C("new_vs_repeat", "year_month")], "Y": [M("New Customer Orders"), M("Repeat Customer Orders")]},
          "New vs repeat customer orders by month (static, ignores slicers)")
    p.add("delayScore", "clusteredColumnChart", (660, ROW3[0], 300, ROW3[1]), {"Category": [C("fact_reviews", "review_score")], "Y": [M("Avg Days vs Estimate by Score")]},
          "Avg days vs estimate by review score (association only)", sort=(C("fact_reviews", "review_score"), "Ascending"))
    p.add("lowCat", "clusteredBarChart", (980, ROW3[0], 280, ROW3[1]), {"Category": [C("dim_product", "product_category_english")], "Y": [M("K17 Lowest Score Category")]},
          "10 lowest-scoring categories (200+ reviews)", sort=(M("K17 Lowest Score Category"), "Ascending"))
    for t in ("rfmSize", "rfmHeat", "newRepeat"):
        p.no_filter += [("slicerMonth", t), ("slicerState", t)]
    return p


def page_check():
    p = Page("p4_check", "Check page", hidden=True)
    p.text("title", "Check page: DAX measures vs Python expected values (hidden before publishing)", (20, 10, 1000, 44), size="14pt")
    p.card("notOk", "Checks Not OK", (1060, 2, 200, 70), title="Checks not OK (must be 0)")
    p.add("checks", "tableEx", (20, 76, 1240, 634), {"Values": [C("check_expected", "check_id"), C("check_expected", "measure"), C("check_expected", "filter_context"),
                                                              M("Check Expected"), M("Check Actual"), M("Check Difference"), M("Check Status")]},
          "Every row must read OK", sort=(C("check_expected", "check_id"), "Ascending"))
    return p


def build_report():
    sr = RP / "StaticResources"
    # base theme: newest one shipped with the local Power BI Desktop, else the copy already in the repo
    src = PBI_BIN / "bin" / "WebView2Resources" / "minerva" / "sharedresources" / "BaseThemes" if PBI_BIN else sr / "SharedResources" / "BaseThemes"
    base = sorted(src.glob("*CY2*.json"), key=lambda f: (f.name.startswith("Fluent2"), f.name))[-1]
    base_name, base_bytes = base.name, base.read_bytes()
    shutil.rmtree(RP, ignore_errors=True)
    d = RP / "definition"
    pages = [page_exec(), page_ops(), page_cx(), page_check()]
    active = os.environ.get("PBIP_ACTIVE_PAGE", pages[0].key)  # lets scripted screenshots open a chosen page
    (sr / "SharedResources" / "BaseThemes").mkdir(parents=True, exist_ok=True)
    (sr / "SharedResources" / "BaseThemes" / base_name).write_bytes(base_bytes)
    base = Path(base_name)
    (sr / "RegisteredResources").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(PB / "theme_light.json", sr / "RegisteredResources" / "theme_light.json")
    wjson(RP / "definition.pbir", {"version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    wjson(RP / ".platform", {"$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
                             "metadata": {"type": "Report", "displayName": NAME}, "config": {"version": "2.0", "logicalId": tag("report")}})
    wjson(d / "version.json", {"$schema": SCH + "versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    wjson(d / "report.json", {
        "$schema": SCH + "report/3.2.0/schema.json",
        "themeCollection": {"baseTheme": {"name": base.stem, "reportVersionAtImport": {"visual": "2.4.0", "report": "3.0.0", "page": "2.0.0"}, "type": "SharedResources"},
                            "customTheme": {"name": "theme_light.json", "reportVersionAtImport": {"visual": "2.4.0", "report": "3.0.0", "page": "2.0.0"}, "type": "RegisteredResources"}},
        "resourcePackages": [
            {"name": "SharedResources", "type": "SharedResources", "items": [{"name": base.stem, "path": f"BaseThemes/{base.name}", "type": "BaseTheme"}]},
            {"name": "RegisteredResources", "type": "RegisteredResources", "items": [{"name": "theme_light.json", "path": "theme_light.json", "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "defaultDrillFilterOtherVisuals": True, "allowChangeFilterTypes": True, "useEnhancedTooltips": True}})
    wjson(d / "pages" / "pages.json", {"$schema": SCH + "pagesMetadata/1.0.0/schema.json", "pageOrder": [p.key for p in pages], "activePageName": active})
    for p in pages:
        pj = {"$schema": SCH + "page/2.0.0/schema.json", "name": p.key, "displayName": p.title, "displayOption": "FitToPage", "height": 720, "width": 1280}
        if p.hidden:
            pj["visibility"] = "HiddenInViewMode"
        if p.no_filter:
            pj["visualInteractions"] = [{"source": s, "target": t, "type": "NoFilter"} for s, t in p.no_filter]
        wjson(d / "pages" / p.key / "page.json", pj)
        for v in p.visuals:
            wjson(d / "pages" / p.key / "visuals" / v["name"] / "visual.json", v)
    wjson(PB / f"{NAME}.pbip", {"$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
                                "version": "1.0", "artifacts": [{"report": {"path": f"{NAME}.Report"}}], "settings": {"enableAutoRecovery": True}})
    return pages


if __name__ == "__main__":
    ce = helper_csvs()
    ms = build_model(ce)
    pages = build_report()
    print("measures:", len(ms), "| pages:", len(pages), "| visuals:", sum(len(p.visuals) for p in pages))
