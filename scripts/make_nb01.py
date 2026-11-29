import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from nbtools import build

cells = [
("md", """# 01 Exploration
Row counts, keys, nulls, statuses and the four Phase 1 confirmations (thin months, multi-review orders, RFM frequency buckets, order statuses). Every table saved here lands in reports/results/ and feeds the docs."""),
("code", """
import sys, pathlib
sys.path.insert(0, str(pathlib.Path.cwd().parent / "scripts"))
import pandas as pd, numpy as np
from common import *
pd.set_option("display.width", 200); pd.set_option("display.max_columns", 30)
d = {k: read_raw(k) for k in RAW_FILES if k != "geolocation"}
"""),
("md", "## 1. Row counts, all 9 files (geolocation is counted in chunks, not loaded)"),
("code", """
geo_rows = 0
for ch in pd.read_csv(RAW / RAW_FILES["geolocation"], chunksize=250_000, usecols=[0]):
    geo_rows += len(ch)
counts = {k: len(v) for k, v in d.items()}
counts["geolocation"] = geo_rows
rc = pd.DataFrame({"table": list(counts), "rows": list(counts.values()),
                   "file": [RAW_FILES[k] for k in counts]})
rc["columns"] = [d[k].shape[1] if k in d else 5 for k in rc.table]
save_df(rc, "p1_row_counts"); rc
"""),
("md", "## 2. Keys and nulls"),
("code", """
keys = pd.DataFrame([
 ("orders", "order_id", d["orders"].order_id.is_unique),
 ("customers", "customer_id", d["customers"].customer_id.is_unique),
 ("customers", "customer_unique_id (not unique by design)", d["customers"].customer_unique_id.is_unique),
 ("sellers", "seller_id", d["sellers"].seller_id.is_unique),
 ("products", "product_id", d["products"].product_id.is_unique),
 ("items", "(order_id, order_item_id)", not d["items"].duplicated(["order_id","order_item_id"]).any()),
 ("payments", "(order_id, payment_sequential)", not d["payments"].duplicated(["order_id","payment_sequential"]).any()),
 ("reviews", "review_id", d["reviews"].review_id.is_unique),
 ("reviews", "order_id", d["reviews"].order_id.is_unique),
], columns=["table", "key", "is_unique"])
save_df(keys, "p1_key_checks")
nulls = pd.concat({k: v.isna().sum()[lambda s: s > 0] for k, v in d.items()}).rename("nulls").reset_index()
nulls.columns = ["table", "column", "nulls"]
save_df(nulls, "p1_null_counts")
display(keys); display(nulls)
"""),
("md", "## 3. Referential integrity"),
("code", """
o, it, pay, rv, cu = d["orders"], d["items"], d["payments"], d["reviews"], d["customers"]
ri = pd.DataFrame([
 ("items.order_id not in orders", int((~it.order_id.isin(o.order_id)).sum())),
 ("payments.order_id not in orders", int((~pay.order_id.isin(o.order_id)).sum())),
 ("reviews.order_id not in orders", int((~rv.order_id.isin(o.order_id)).sum())),
 ("orders.customer_id not in customers", int((~o.customer_id.isin(cu.customer_id)).sum())),
 ("items.seller_id not in sellers", int((~it.seller_id.isin(d["sellers"].seller_id)).sum())),
 ("items.product_id not in products", int((~it.product_id.isin(d["products"].product_id)).sum())),
 ("orders without any item", int((~o.order_id.isin(it.order_id)).sum())),
 ("orders without any payment", int((~o.order_id.isin(pay.order_id)).sum())),
 ("orders without any review", int((~o.order_id.isin(rv.order_id)).sum())),
], columns=["check", "rows"])
save_df(ri, "p1_referential_integrity"); ri
"""),
("md", "## 4. Confirmation: order statuses"),
("code", """
st = o.order_status.value_counts().rename_axis("order_status").reset_index(name="orders")
st["share"] = (st.orders / st.orders.sum()).round(5)
st["with_items"] = [int(o[o.order_status == s].order_id.isin(it.order_id).sum()) for s in st.order_status]
st["delivered_date_null"] = [int(o[o.order_status == s].order_delivered_customer_date.isna().sum()) for s in st.order_status]
save_df(st, "p1_order_statuses"); st
"""),
("md", "## 5. Delivery timestamp anomalies (delivered orders)"),
("code", """
dl = o[o.order_status == "delivered"]
an = pd.DataFrame([
 ("delivered, customer delivery date missing", int(dl.order_delivered_customer_date.isna().sum())),
 ("delivered, carrier date missing", int(dl.order_delivered_carrier_date.isna().sum())),
 ("delivered date before purchase", int((dl.order_delivered_customer_date < dl.order_purchase_timestamp).sum())),
 ("delivered date before carrier date", int((dl.order_delivered_customer_date < dl.order_delivered_carrier_date).sum())),
 ("not delivered but has customer delivery date", int(o[o.order_status != "delivered"].order_delivered_customer_date.notna().sum())),
 ("estimated date before purchase", int((o.order_estimated_delivery_date < o.order_purchase_timestamp).sum())),
 ("estimated date has a time part", int((o.order_estimated_delivery_date.dt.normalize() != o.order_estimated_delivery_date).sum())),
 ("delivered, delivery > 100 days after purchase", int(((dl.order_delivered_customer_date - dl.order_purchase_timestamp).dt.days > 100).sum())),
], columns=["check", "orders"])
save_df(an, "p1_delivery_anomalies"); an
"""),
("md", """## 6. Confirmation: thin months for K4
Delivered orders per purchase month. A month is excluded from K4 when it is a partial or ramp-up month; the evidence is the order count and the neighbours."""),
("code", """
dl = o[o.order_status == "delivered"].copy()
dl["month"] = dl.order_purchase_timestamp.dt.to_period("M").astype(str)
mc = dl.groupby("month").size().rename("delivered_orders").reset_index()
mc["all_orders"] = mc.month.map(o.assign(month=o.order_purchase_timestamp.dt.to_period("M").astype(str)).groupby("month").size())
mc["in_k4_window"] = (mc.month >= COMPLETE_FROM) & (mc.month <= COMPLETE_TO)
save_df(mc, "p1_monthly_orders"); mc
"""),
("md", """Reading: 2016-09 to 2016-12 hold 1, 265, 0 (no November orders) and 1 delivered orders, and 2018-09 / 2018-10 hold under 20 (the extract was cut off). Both ends are partial. Jan 2017 (750) is the first usable month. Window used for K4: **2017-01 to 2018-08**. MoM growth is first defined for 2017-02."""),
("md", "## 7. Confirmation: orders with several reviews"),
("code", """
per = rv.groupby("order_id").size()
multi = per[per > 1]
rv2 = rv[rv.order_id.isin(multi.index)].sort_values(["order_id", "review_answer_timestamp"])
tie = rv2.duplicated(["order_id", "review_answer_timestamp"], keep=False)
dup_review_ids = rv.review_id.duplicated(keep=False)
rm = pd.DataFrame([
 ("reviews rows", len(rv)), ("distinct orders reviewed", rv.order_id.nunique()),
 ("orders with 2+ reviews", len(multi)), ("max reviews on one order", int(per.max())),
 ("rows of multi-review orders", len(rv2)),
 ("multi-review orders whose scores differ", int(rv2.groupby("order_id").review_score.nunique().gt(1).sum())),
 ("multi-review rows tied on answer timestamp", int(tie.sum())),
 ("review_id values that repeat across rows", int(dup_review_ids.sum())),
], columns=["metric", "value"])
save_df(rm, "p1_multi_review"); rm
"""),
("md", "Rule kept: latest review by answer timestamp, ties broken by review_id (deterministic, same in SQL)."),
("md", "## 8. Confirmation: RFM frequency buckets (delivered orders per customer_unique_id)"),
("code", """
dd = dl.merge(cu[["customer_id", "customer_unique_id"]], on="customer_id")
freq = dd.groupby("customer_unique_id").size()
fb = pd.cut(freq, [0, 1, 2, np.inf], labels=["1", "2", "3+"]).value_counts().sort_index().rename_axis("frequency_bucket").reset_index(name="customers")
fb["share"] = (fb.customers / fb.customers.sum()).round(5)
fb["max_orders"] = freq.max()
save_df(fb, "p1_rfm_frequency"); fb
"""),
("md", "Reading: the large majority buy once, so 1 / 2 / 3+ is lopsided but still the frozen definition and it makes sense for this marketplace. Segments therefore lean on recency and monetary quintiles for the single-purchase group (Phase 2 defines the segment rules)."),
("md", "## 9. Customers, sellers, products, geography"),
("code", """
ge = {}
zips = set()
for ch in pd.read_csv(RAW / RAW_FILES["geolocation"], chunksize=250_000, usecols=["geolocation_zip_code_prefix"], dtype=str):
    zips.update(ch.geolocation_zip_code_prefix.unique())
cz, sz = set(cu.customer_zip_code_prefix), set(d["sellers"].seller_zip_code_prefix)
misc = pd.DataFrame([
 ("distinct customer_id", cu.customer_id.nunique()), ("distinct customer_unique_id", cu.customer_unique_id.nunique()),
 ("distinct sellers", d["sellers"].seller_id.nunique()), ("distinct products", d["products"].product_id.nunique()),
 ("product categories (pt)", d["products"].product_category_name.nunique()),
 ("products with null category", int(d["products"].product_category_name.isna().sum())),
 ("categories missing from translation", int((~d["products"].product_category_name.dropna().drop_duplicates().isin(d["translation"].product_category_name)).sum())),
 ("distinct zip prefixes in geolocation", len(zips)),
 ("customer zip prefixes not in geolocation", len(cz - zips)), ("seller zip prefixes not in geolocation", len(sz - zips)),
 ("customer states", cu.customer_state.nunique()),
], columns=["metric", "value"])
save_df(misc, "p1_entities"); misc
"""),
("md", "## 10. Payments vs price + freight (why revenue is not summed from payments)"),
("code", """
pp = pay.groupby("order_id").agg(payment_rows=("payment_sequential", "size"), paid=("payment_value", "sum"))
ip = it.groupby("order_id").agg(price=("price", "sum"), freight=("freight_value", "sum"), items=("order_item_id", "size"))
x = ip.join(pp, how="left")
x["variance"] = (x.paid - (x.price + x.freight)).round(2)
pm = pd.DataFrame([
 ("orders with 2+ payment rows", int((pp.payment_rows > 1).sum())),
 ("orders with 2+ items", int((ip["items"] > 1).sum())),
 ("orders with items and payments", int(x.paid.notna().sum())),
 ("orders where |paid - (price+freight)| > 0.01", int((x.variance.abs() > 0.01).sum())),
 ("sum price (all orders with items)", round(ip.price.sum(), 2)),
 ("sum paid (same orders)", round(x.paid.sum(), 2)),
 ("payment rows with value 0", int((pay.payment_value == 0).sum())),
], columns=["metric", "value"])
save_df(pm, "p1_payment_vs_price"); pm
"""),
("md", "## 11. Outlier review (reported, nothing dropped)"),
("code", """
q = it[["price", "freight_value"]].describe(percentiles=[.5, .95, .99, .999]).T.reset_index().rename(columns={"index": "column"})
save_df(q, "p1_price_distribution"); q
"""),
]
build(str(__import__("pathlib").Path(__file__).parents[1] / "notebooks" / "01_exploration.ipynb"), cells)
