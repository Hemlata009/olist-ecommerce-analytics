import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from nbtools import build

cells = [
("md", """# 02 Cleaning and star schema
Builds the 9-table star schema into data/processed, logs every null/outlier treatment with its business reason, runs validation checks (including the no-revenue-inflation test, R2) and writes reports/data_quality_report.md from the saved results. Nothing is dropped without a named rule."""),
("code", """
import sys, pathlib
sys.path.insert(0, str(pathlib.Path.cwd().parent / "scripts"))
import pandas as pd, numpy as np
from collections import Counter
from common import *
pd.set_option("display.width", 200); pd.set_option("display.max_columns", 40)
raw = {k: read_raw(k) for k in RAW_FILES if k != "geolocation"}
treat = []
def log(area, rule, rows, reason):
    treat.append({"area": area, "rule": rule, "rows_affected": int(rows), "business_reason": reason})
"""),
("md", "## dim_geography: geolocation aggregated by zip prefix, read in chunks"),
("code", """
agg = None; city_counts = Counter(); state_counts = Counter(); raw_rows = 0
for ch in pd.read_csv(RAW / RAW_FILES["geolocation"], chunksize=200_000, dtype={"geolocation_zip_code_prefix": str}):
    raw_rows += len(ch)
    g = ch.groupby("geolocation_zip_code_prefix").agg(lat=("geolocation_lat", "sum"), lng=("geolocation_lng", "sum"), n=("geolocation_lat", "size"))
    agg = g if agg is None else agg.add(g, fill_value=0)
    for (z, c), n in ch.groupby(["geolocation_zip_code_prefix", "geolocation_city"]).size().items(): city_counts[(z, c)] += n
    for (z, s), n in ch.groupby(["geolocation_zip_code_prefix", "geolocation_state"]).size().items(): state_counts[(z, s)] += n
def top(counter):
    best = {}
    for (z, v), n in counter.items():
        if z not in best or n > best[z][0] or (n == best[z][0] and v < best[z][1]):
            best[z] = (n, v)
    return {z: v for z, (n, v) in best.items()}
geo = pd.DataFrame({"zip_code_prefix": agg.index, "lat": (agg.lat / agg.n).values, "lng": (agg.lng / agg.n).values, "geo_points": agg.n.astype(int).values})
geo["city"] = geo.zip_code_prefix.map(top(city_counts)); geo["state"] = geo.zip_code_prefix.map(top(state_counts))
log("geolocation", "Aggregate raw points to one row per zip prefix (mean lat/lng, most frequent city/state)", raw_rows - len(geo), "Raw file has many points per prefix and would multiply any join; one row per prefix keeps joins one-to-one")
geo.shape, raw_rows
"""),
("md", "## dim_customer, dim_seller, dim_product, dim_date"),
("code", """
cu, se, pr, tr = raw["customers"], raw["sellers"], raw["products"], raw["translation"]
miss_c = sorted(set(cu.customer_zip_code_prefix) - set(geo.zip_code_prefix))
miss_s = sorted(set(se.seller_zip_code_prefix) - set(geo.zip_code_prefix))
extra = pd.concat([
    cu[cu.customer_zip_code_prefix.isin(miss_c)].groupby("customer_zip_code_prefix").agg(city=("customer_city", lambda s: s.mode().iat[0]), state=("customer_state", lambda s: s.mode().iat[0])).reset_index().rename(columns={"customer_zip_code_prefix": "zip_code_prefix"}),
    se[se.seller_zip_code_prefix.isin(miss_s)].groupby("seller_zip_code_prefix").agg(city=("seller_city", lambda s: s.mode().iat[0]), state=("seller_state", lambda s: s.mode().iat[0])).reset_index().rename(columns={"seller_zip_code_prefix": "zip_code_prefix"}),
]).drop_duplicates("zip_code_prefix")
extra = extra[~extra.zip_code_prefix.isin(geo.zip_code_prefix)]
extra["geo_points"] = 0
dim_geography = pd.concat([geo, extra], ignore_index=True).sort_values("zip_code_prefix").reset_index(drop=True)
log("dim_geography", "Add prefixes missing from geolocation with null lat/lng and city/state from the customer or seller row", len(extra), "Keeps every customer and seller joinable; coordinates are unknown, not guessed")

dim_customer = cu[["customer_id", "customer_unique_id", "customer_zip_code_prefix", "customer_city", "customer_state"]].copy()
dim_seller = se[["seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"]].copy()

pr = pr.rename(columns={"product_name_lenght": "name_length", "product_description_lenght": "description_length", "product_photos_qty": "photos_qty",
                        "product_weight_g": "weight_g", "product_length_cm": "length_cm", "product_height_cm": "height_cm", "product_width_cm": "width_cm"})
dim_product = pr.merge(tr.rename(columns={"product_category_name_english": "product_category_english"}), on="product_category_name", how="left")
untrans = dim_product.product_category_name.notna() & dim_product.product_category_english.isna()
dim_product.loc[untrans, "product_category_english"] = dim_product.loc[untrans, "product_category_name"]
nocat = dim_product.product_category_name.isna()
dim_product.loc[nocat, "product_category_english"] = "unknown"
log("dim_product", "Label products with no category as 'unknown'", nocat.sum(), "Their sales are real revenue; dropping them would understate K1 and K5")
log("dim_product", "Keep the Portuguese name for products whose category is missing from the translation file (2 categories)", untrans.sum(), "Two categories have no translation; they stay visible instead of becoming null")
log("dim_product", "Leave null weight and dimensions as null", dim_product.weight_g.isna().sum(), "Imputing would invent data and no KPI uses them")
log("dim_product", "Rename misspelled columns (lenght -> length)", 0, "Readability only")
dim_product = dim_product[["product_id", "product_category_name", "product_category_english", "name_length", "description_length", "photos_qty", "weight_g", "length_cm", "height_cm", "width_cm"]]

cal = pd.DataFrame({"date": pd.date_range("2016-09-01", "2018-12-31")})
cal["date_key"] = cal.date.dt.strftime("%Y%m%d").astype(int)
cal["year"] = cal.date.dt.year; cal["quarter"] = cal.date.dt.quarter; cal["month"] = cal.date.dt.month
cal["month_name"] = cal.date.dt.month_name(); cal["year_month"] = cal.date.dt.strftime("%Y-%m")
cal["month_start"] = cal.date.dt.to_period("M").dt.to_timestamp()
cal["day_of_week"] = cal.date.dt.dayofweek + 1; cal["day_name"] = cal.date.dt.day_name(); cal["is_weekend"] = cal.day_of_week >= 6
cal["is_complete_month"] = (cal.year_month >= COMPLETE_FROM) & (cal.year_month <= COMPLETE_TO)
dim_date = cal[["date_key", "date", "year", "quarter", "month", "month_name", "year_month", "month_start", "day_of_week", "day_name", "is_weekend", "is_complete_month"]]
log("dim_date", "Flag 2017-01..2018-08 as complete months", (~dim_date.is_complete_month).sum(), "Months outside have too few orders for MoM growth (see 01_exploration)")
dim_geography.shape, dim_product.shape, dim_date.shape
"""),
("md", "## Order-level aggregates (payments and items aggregated BEFORE joining)"),
("code", """
o, it, pay, rv = raw["orders"].copy(), raw["items"], raw["payments"], raw["reviews"]
ia = it.groupby("order_id").agg(item_count=("order_item_id", "size"), items_price=("price", "sum"), freight_total=("freight_value", "sum")).reset_index()
pa = pay.groupby("order_id").agg(payment_total=("payment_value", "sum"), payment_rows=("payment_sequential", "size")).reset_index()
fo = o.merge(ia, on="order_id", how="left").merge(pa, on="order_id", how="left")
assert len(fo) == len(o)
no_items = fo.item_count.isna()
fo[["item_count", "items_price", "freight_total"]] = fo[["item_count", "items_price", "freight_total"]].fillna(0)
fo["item_count"] = fo.item_count.astype(int)
fo["payment_rows"] = fo.payment_rows.fillna(0).astype(int)
log("fact_orders", "Orders with no items get item_count 0 and price 0", no_items.sum(), "Mostly canceled/unavailable orders; they never produced revenue")
log("fact_orders", "Order with no payment keeps payment_total null", fo.payment_total.isna().sum(), "Unknown is not zero")
fo["payment_variance"] = (fo.payment_total - fo.items_price - fo.freight_total).round(2)
with_items = fo.item_count > 0
log("fact_orders", "Report payment vs price+freight variance for orders with items, no adjustment", (with_items & (fo.payment_variance.abs() > 0.01)).sum(), "Instalment interest and vouchers explain gaps; revenue is defined on item price so it is unaffected")
log("fact_orders", "Orders with payments but no items: keep, price 0", (~with_items & fo.payment_total.notna()).sum(), "Payment captured before cancellation/unavailability; no product revenue")
fo = fo.rename(columns={"order_purchase_timestamp": "purchase_ts", "order_approved_at": "approved_ts", "order_delivered_carrier_date": "carrier_ts",
                        "order_delivered_customer_date": "delivered_customer_ts", "order_estimated_delivery_date": "estimated_delivery_ts"})
fo["is_delivered"] = fo.order_status == "delivered"
ok = fo.is_delivered & fo.delivered_customer_ts.notna()
fo["delivery_days"] = np.where(ok, (fo.delivered_customer_ts - fo.purchase_ts).dt.total_seconds() / 86400, np.nan).round(6)
fo["days_vs_estimate"] = pd.Series(np.where(ok, (fo.delivered_customer_ts.dt.normalize() - fo.estimated_delivery_ts.dt.normalize()).dt.days, np.nan), index=fo.index).astype("Int64")
fo["is_late"] = pd.Series(np.where(ok, fo.days_vs_estimate > 0, None), index=fo.index, dtype="object")
for c, n in (("purchase", "purchase_ts"), ("delivered", "delivered_customer_ts"), ("estimated", "estimated_delivery_ts")):
    fo[f"{c}_date_key"] = fo[n].dt.strftime("%Y%m%d").astype("float").astype("Int64")
log("fact_orders", "Delivered orders with no delivery date: keep, delivery metrics null", (fo.is_delivered & fo.delivered_customer_ts.isna()).sum(), "They are still delivered revenue (K1/K2) but cannot be timed (K8-K11 denominators exclude them)")
log("fact_orders", "Non-delivered orders with a delivery date: keep raw date, delivery metrics null", (~fo.is_delivered & fo.delivered_customer_ts.notna()).sum(), "Status says not delivered; delivery KPIs follow status")
log("fact_orders", "Delivered before carrier handover: keep", ((fo.delivered_customer_ts < fo.carrier_ts) & fo.is_delivered).sum(), "Carrier scan lag; customer delivery date is the KPI input")
log("fact_orders", "Very long deliveries (101+ days): keep, flagged in report", ((fo.delivery_days >= 101)).sum(), "Genuine slow cases are the point of K8/K11; tests use rank statistics so they do not dominate")
fact_orders = fo[["order_id", "customer_id", "order_status", "purchase_ts", "approved_ts", "carrier_ts", "delivered_customer_ts", "estimated_delivery_ts",
                  "purchase_date_key", "delivered_date_key", "estimated_date_key", "item_count", "items_price", "freight_total", "payment_total", "payment_rows",
                  "payment_variance", "is_delivered", "delivery_days", "days_vs_estimate", "is_late"]]
fact_orders.shape
"""),
("md", "## fact_order_items, fact_payments, fact_reviews"),
("code", """
fact_order_items = it.rename(columns={"shipping_limit_date": "shipping_limit_ts"})[["order_id", "order_item_id", "product_id", "seller_id", "shipping_limit_ts", "price", "freight_value"]]
fact_payments = pay[["order_id", "payment_sequential", "payment_type", "payment_installments", "payment_value"]]
log("fact_payments", "Keep zero-value payments", (pay.payment_value == 0).sum(), "Voucher/not_defined rows are real events and add 0 to totals")
r = rv.sort_values(["order_id", "review_answer_timestamp", "review_id"])
r["reviews_for_order"] = r.groupby("order_id").review_id.transform("size")
kept = r.groupby("order_id").tail(1).copy()
log("fact_reviews", "Keep the latest review per order by answer timestamp, ties by review_id", len(rv) - len(kept), "Frozen K13 rule; prevents double-counting an order; no ties existed (01_exploration)")
kept["has_comment_title"] = kept.review_comment_title.notna(); kept["has_comment_message"] = kept.review_comment_message.notna()
log("fact_reviews", "Do not store review text", len(kept), "No KPI uses it; keeps the table small and avoids personal free text")
fact_reviews = kept.rename(columns={"review_creation_date": "review_creation_ts", "review_answer_timestamp": "review_answer_ts"})[
    ["order_id", "review_id", "review_score", "has_comment_title", "has_comment_message", "review_creation_ts", "review_answer_ts", "reviews_for_order"]]
fact_order_items.shape, fact_payments.shape, fact_reviews.shape
"""),
("md", "## Write star schema"),
("code", """
star = dict(fact_orders=fact_orders, fact_order_items=fact_order_items, fact_payments=fact_payments, fact_reviews=fact_reviews,
            dim_customer=dim_customer, dim_seller=dim_seller, dim_product=dim_product, dim_date=dim_date, dim_geography=dim_geography)
assert list(star) == TABLES
for n, df in star.items():
    df.to_csv(PROC / f"{n}.csv", index=False)
sizes = pd.DataFrame({"table": list(star), "rows": [len(v) for v in star.values()], "columns": [v.shape[1] for v in star.values()]})
save_df(sizes, "p2_table_sizes"); sizes
"""),
("md", """## Validation checks
Every check must pass or this notebook fails. R2: the sum of item price must equal K1 (the delivered-order revenue) before and after every join."""),
("code", """
checks = []
def chk(name, ok, detail=""):
    checks.append({"check": name, "passed": bool(ok), "detail": str(detail)})
for t, k in [("fact_orders", ["order_id"]), ("fact_order_items", ["order_id", "order_item_id"]), ("fact_payments", ["order_id", "payment_sequential"]),
             ("fact_reviews", ["order_id"]), ("dim_customer", ["customer_id"]), ("dim_seller", ["seller_id"]), ("dim_product", ["product_id"]),
             ("dim_date", ["date_key"]), ("dim_geography", ["zip_code_prefix"])]:
    chk(f"{t} primary key unique", not star[t].duplicated(k).any(), k)
fk = [("fact_orders", "customer_id", "dim_customer", "customer_id"), ("fact_order_items", "order_id", "fact_orders", "order_id"),
      ("fact_order_items", "product_id", "dim_product", "product_id"), ("fact_order_items", "seller_id", "dim_seller", "seller_id"),
      ("fact_payments", "order_id", "fact_orders", "order_id"), ("fact_reviews", "order_id", "fact_orders", "order_id"),
      ("dim_customer", "customer_zip_code_prefix", "dim_geography", "zip_code_prefix"), ("dim_seller", "seller_zip_code_prefix", "dim_geography", "zip_code_prefix"),
      ("fact_orders", "purchase_date_key", "dim_date", "date_key")]
for ct, cc, pt, pc in fk:
    bad = (~star[ct][cc].dropna().isin(star[pt][pc])).sum()
    chk(f"{ct}.{cc} -> {pt}.{pc} no orphans", bad == 0, f"orphans={bad}")
chk("raw row counts preserved: orders", len(fact_orders) == len(raw["orders"]))
chk("raw row counts preserved: items", len(fact_order_items) == len(raw["items"]))
chk("raw row counts preserved: payments", len(fact_payments) == len(raw["payments"]))
chk("one review per reviewed order", len(fact_reviews) == rv.order_id.nunique())
chk("review score in 1..5", fact_reviews.review_score.between(1, 5).all())
chk("price and freight non-negative", (fact_order_items.price >= 0).all() and (fact_order_items.freight_value >= 0).all())
chk("no order delivered before purchase", not (fact_orders.delivery_days < 0).any())
chk("payment_rows sum equals payment rows", fact_orders.payment_rows.sum() == len(fact_payments))
chk("K9 + K10 partition: late + on-time = timed delivered", fact_orders.is_late.notna().sum() == (fact_orders.is_delivered & fact_orders.delivered_customer_ts.notna()).sum())
pd.DataFrame(checks)
"""),
("md", "### R2: no revenue inflation across joins"),
("code", """
deliv = fact_orders[fact_orders.is_delivered][["order_id", "customer_id", "purchase_date_key"]]
K1 = round(fact_order_items.merge(deliv[["order_id"]], on="order_id").price.sum(), 2)
base = fact_order_items.merge(deliv, on="order_id")
steps = [("items INNER JOIN delivered orders (K1)", base)]
steps.append(("+ dim_customer", base.merge(dim_customer, on="customer_id", how="left")))
steps.append(("+ dim_customer + dim_geography (customer zip)", base.merge(dim_customer, on="customer_id", how="left").merge(dim_geography, left_on="customer_zip_code_prefix", right_on="zip_code_prefix", how="left")))
steps.append(("+ dim_product", base.merge(dim_product, on="product_id", how="left")))
steps.append(("+ dim_seller", base.merge(dim_seller, on="seller_id", how="left")))
steps.append(("+ dim_date (purchase)", base.merge(dim_date, left_on="purchase_date_key", right_on="date_key", how="left")))
steps.append(("+ fact_reviews (one per order)", base.merge(fact_reviews[["order_id", "review_score"]], on="order_id", how="left")))
pay_agg = fact_payments.groupby("order_id").payment_value.sum().rename("paid").reset_index()
steps.append(("+ payments aggregated to order level", base.merge(pay_agg, on="order_id", how="left")))
rows = [{"step": n, "rows": len(d), "sum_item_price": round(d.price.sum(), 2), "equals_K1": round(d.price.sum(), 2) == K1} for n, d in steps]
naive = base.merge(fact_payments[["order_id", "payment_value"]], on="order_id", how="left")
rows.append({"step": "NEGATIVE CONTROL: + raw payment rows (not aggregated)", "rows": len(naive), "sum_item_price": round(naive.price.sum(), 2), "equals_K1": round(naive.price.sum(), 2) == K1})
naive2 = base.merge(raw["reviews"][["order_id", "review_score"]], on="order_id", how="left")
rows.append({"step": "NEGATIVE CONTROL: + raw reviews (not deduplicated)", "rows": len(naive2), "sum_item_price": round(naive2.price.sum(), 2), "equals_K1": round(naive2.price.sum(), 2) == K1})
inf = pd.DataFrame(rows); inf["K1"] = K1
save_df(inf, "p2_revenue_join_checks")
for r_ in rows[:-2]: chk("R2 " + r_["step"], r_["equals_K1"], r_["sum_item_price"])
chk("negative controls do inflate revenue (test is sensitive)", not rows[-1]["equals_K1"] and not rows[-2]["equals_K1"])
inf
"""),
("code", """
val = pd.DataFrame(checks); save_df(val, "p2_validation_checks")
tl = pd.DataFrame(treat); save_df(tl, "p2_treatment_log")
failed = val[~val.passed]
assert failed.empty, failed
print(len(val), "checks passed")
tl
"""),
("md", "## Data quality report (generated from saved results)"),
("code", """
def md(df, floatfmt=None):
    cols = list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for _, row in df.iterrows():
        out.append("| " + " | ".join(("" if pd.isna(v) else (f"{v:,.2f}" if isinstance(v, float) and not float(v).is_integer() else (f"{int(v):,}" if isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool) else str(v)))) for v in row) + " |")
    return "\\n".join(out)
rc = pd.read_csv(RES / "p1_row_counts.csv"); nl = pd.read_csv(RES / "p1_null_counts.csv"); st = pd.read_csv(RES / "p1_order_statuses.csv")
an = pd.read_csv(RES / "p1_delivery_anomalies.csv"); pm = pd.read_csv(RES / "p1_payment_vs_price.csv"); mr = pd.read_csv(RES / "p1_multi_review.csv")
ri = pd.read_csv(RES / "p1_referential_integrity.csv")
report = f'''# Data quality report

Generated by notebooks/02_cleaning.ipynb from saved results in reports/results/ (p1_*.csv from 01_exploration, p2_*.csv from this notebook). Nothing is typed by hand.

## 1. Source row counts
{md(rc)}

## 2. Nulls in the raw data
{md(nl)}

## 3. Referential integrity (raw)
{md(ri)}

## 4. Order statuses
{md(st)}

## 5. Delivery timestamp anomalies
{md(an)}

## 6. Reviews
{md(mr)}

## 7. Payments vs item price + freight
{md(pm)}

## 8. Treatment log (every null, outlier and duplicate decision)
{md(tl)}

## 9. Star schema produced
{md(sizes)}

## 10. Validation checks ({len(val)} run, {int(val.passed.sum())} passed)
{md(val)}

## 11. Revenue inflation test (R2)
Item price summed after each join must equal K1 = {K1:,.2f} BRL. The two negative controls show what happens when the one-to-many tables are joined unaggregated.
{md(inf.drop(columns="K1"))}
'''
(ROOT / "reports" / "data_quality_report.md").write_text(report)
len(report)
"""),
]
build(str(__import__("pathlib").Path(__file__).parents[1] / "notebooks" / "02_cleaning.ipynb"), cells)
