import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from nbtools import build

cells = [
("md", """# 03 EDA and analysis (questions A1-C5)
Every KPI comes from scripts/kpis.py, the same definitions that reconcile with SQL. Every number used later in reports is saved to reports/results/eda_*.csv|json; charts go to reports/figures/. Statistics are simple (Spearman, Mann-Whitney) and every association is labelled as such: correlation is not causation."""),
("code", """
import sys, pathlib
sys.path.insert(0, str(pathlib.Path.cwd().parent / "scripts"))
import numpy as np, pandas as pd, matplotlib
import matplotlib.pyplot as plt
from scipy import stats
from common import *
import kpis
pd.set_option("display.width", 200); pd.set_option("display.max_columns", 30)
CAT = ["#3B6FB6", "#E69F00", "#7B5EA7", "#6B7280", "#8C564B", "#D6629B", "#17A2B8", "#B59B2E"]
ON, LATE = "#2E8B57", "#C0392B"
plt.rcParams.update({"figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.alpha": .25, "axes.axisbelow": True, "font.size": 10})
t = kpis.load_tables(); V = kpis.compute_all(t)
fo = t["fact_orders"].merge(t["dim_customer"][["customer_id", "customer_unique_id", "customer_state"]], on="customer_id")
fo["year_month"] = fo.purchase_ts.dt.strftime("%Y-%m")
def fig_save(fig, name):
    fig.tight_layout(); fig.savefig(FIG / f"{name}.png", dpi=130); plt.show()
def put(df, name): save_df(df, f"eda_{name}"); return df
"""),
("md", "## A1 Revenue, orders and basket size over time (K1 K2 K3)"),
("code", """
m = V["k1_monthly"].merge(V["k2_monthly"]).merge(V["k3_monthly"]); put(m, "monthly_revenue_orders_aov")
for col, title, name in (("revenue", "Monthly revenue (BRL, delivered orders, item price)", "a1_revenue"), ("orders", "Monthly delivered orders", "a1_orders"), ("aov", "Average order value (BRL)", "a1_aov")):
    f, ax = plt.subplots(figsize=(9, 3.4)); ax.plot(m.year_month, m[col], color=CAT[0], marker="o", ms=3); ax.set_title(title)
    ax.set_xticks(range(0, len(m), 2)); ax.set_xticklabels(m.year_month[::2], rotation=45, ha="right"); ax.set_ylabel(col); fig_save(f, name)
tot = {k: float(V[k].iloc[0, 0]) for k in ("k1_total", "k2_total", "k3_total")}
inwin = m[(m.year_month >= COMPLETE_FROM) & (m.year_month <= COMPLETE_TO)]
res = {"revenue": tot["k1_total"], "orders": tot["k2_total"], "aov": tot["k3_total"],
       "peak_month": m.loc[m.revenue.idxmax(), "year_month"], "peak_revenue": float(m.revenue.max()),
       "aov_min_in_window": float(inwin.aov.min()), "aov_max_in_window": float(inwin.aov.max()),
       "revenue_2017": float(m[m.year_month.str[:4] == "2017"].revenue.sum()),
       "revenue_2018_jan_aug": float(m[(m.year_month >= "2018-01") & (m.year_month <= "2018-08")].revenue.sum()),
       "revenue_2017_jan_aug": float(m[(m.year_month >= "2017-01") & (m.year_month <= "2017-08")].revenue.sum())}
res["yoy_jan_aug_growth"] = res["revenue_2018_jan_aug"] / res["revenue_2017_jan_aug"] - 1
res
"""),
("md", "## A2 Month-over-month growth (K4, complete months only)"),
("code", """
g = put(V["k4_monthly"], "mom_growth")
f, ax = plt.subplots(figsize=(9, 3.4)); ax.bar(g.year_month, g.mom_growth * 100, color=CAT[0]); ax.axhline(0, color="k", lw=.6)
ax.set_title("Month-over-month revenue growth (%), 2017-02 to 2018-08"); ax.set_xticks(range(len(g))); ax.set_xticklabels(g.year_month, rotation=60, ha="right"); fig_save(f, "a2_mom")
res.update({"mom_best_month": g.loc[g.mom_growth.idxmax(), "year_month"], "mom_best": float(g.mom_growth.max()),
            "mom_worst_month": g.loc[g.mom_growth.idxmin(), "year_month"], "mom_worst": float(g.mom_growth.min()),
            "mom_median": float(g.mom_growth.median()), "mom_2018_median": float(g[g.year_month >= "2018-01"].mom_growth.median())})
g.round(4).head(20)
"""),
("md", "## A3 Category contribution (K5)"),
("code", """
c = V["k5_category"].sort_values("revenue", ascending=False).reset_index(drop=True); c["cum_share"] = c.share.cumsum(); put(c, "category_share")
top = c.head(10).iloc[::-1]
f, ax = plt.subplots(figsize=(8, 4)); ax.barh(top.category, top.share * 100, color=CAT[0]); ax.set_xlabel("% of revenue"); ax.set_title("Top 10 categories by revenue share"); fig_save(f, "a3_top_categories")
res.update({"top10_category_share": float(c.share.head(10).sum()), "top_category": c.category[0], "top_category_share": float(c.share[0]), "categories": len(c),
            "categories_for_80pct": int((c.cum_share < .8).sum() + 1)})
c.head(10).round(4)
"""),
("md", "## A4 Region contribution (K6)"),
("code", """
s = V["k6_state"].sort_values("revenue", ascending=False).reset_index(drop=True); s["cum_share"] = s.share.cumsum(); put(s, "state_share")
f, ax = plt.subplots(figsize=(9, 3.6)); ax.bar(s.state, s.share * 100, color=CAT[0]); ax.set_ylabel("% of revenue"); ax.set_title("Revenue share by customer state"); fig_save(f, "a4_state_share")
res.update({"top_state": s.state[0], "top_state_share": float(s.share[0]), "top3_state_share": float(s.share.head(3).sum()), "sp_rj_mg_share": float(s[s.state.isin(["SP", "RJ", "MG"])].share.sum())})
s.head(8).round(4)
"""),
("md", "## A5 Seller concentration (K7)"),
("code", """
k7 = V["k7_seller"]; put(k7.head(50), "seller_top50")
f, ax = plt.subplots(figsize=(6, 4)); ax.plot(k7["rank"] / len(k7) * 100, k7.cum_share * 100, color=CAT[0]); ax.plot([0, 100], [0, 100], color=CAT[3], ls="--", lw=.8)
ax.set_xlabel("% of sellers (ranked by revenue)"); ax.set_ylabel("cumulative % of revenue"); ax.set_title("Seller revenue concentration"); fig_save(f, "a5_seller_curve")
n80 = int((k7.cum_share < .8).sum() + 1)
res.update({"sellers_with_revenue": len(k7), "top10_seller_share": float(V["k7_top10"].top10_share[0]), "sellers_for_80pct": n80, "sellers_for_80pct_share": n80 / len(k7),
            "top_seller_share": float(k7.share[0]), "median_seller_revenue": float(k7.revenue.median())})
k7.head(10).round(4)
"""),
("md", "## B1 Delivery time and where it is slowest (K8)"),
("code", """
tm = fo[(fo.order_status == "delivered") & fo.delivery_days.notna()].copy()
f, ax = plt.subplots(figsize=(8, 3.6)); ax.hist(tm.delivery_days.clip(upper=60), bins=60, color=CAT[0]); ax.axvline(tm.delivery_days.mean(), color=CAT[1], label=f"mean {tm.delivery_days.mean():.1f}"); ax.axvline(tm.delivery_days.median(), color=CAT[2], label=f"median {tm.delivery_days.median():.1f}")
ax.set_xlabel("days from purchase to delivery (clipped at 60)"); ax.set_ylabel("orders"); ax.set_title("Delivery time distribution"); ax.legend(); fig_save(f, "b1_delivery_hist")
d8 = V["k8_state"].sort_values("avg_days", ascending=False); put(d8, "delivery_days_by_state")
f, ax = plt.subplots(figsize=(9, 3.6)); ax.bar(d8.state, d8.avg_days, color=CAT[0]); ax.set_ylabel("avg days"); ax.set_title("Average delivery time by customer state"); fig_save(f, "b1_state_days")
res.update({"avg_delivery_days": float(V["k8_total"].avg_days[0]), "median_delivery_days": float(V["k8_total"].median_days[0]), "p90_delivery_days": float(tm.delivery_days.quantile(.9)),
            "slowest_state": d8.state.iloc[0], "slowest_state_days": float(d8.avg_days.iloc[0]), "fastest_state": d8.state.iloc[-1], "fastest_state_days": float(d8.avg_days.iloc[-1]),
            "sp_avg_days": float(d8[d8.state == "SP"].avg_days.iloc[0]), "timed_orders": len(tm)})
d8.head(6).round(2)
"""),
("md", "## B2 On-time vs late and how late (K9 K10 K11)"),
("code", """
mo = V["k9_monthly"].merge(V["k8_monthly"][["year_month"]]); put(mo, "ontime_by_month")
f, ax = plt.subplots(figsize=(9, 3.4)); ax.plot(mo.year_month, (1 - mo.ontime_rate) * 100, color=LATE, marker="o", ms=3, label="late"); ax.set_ylabel("% of timed deliveries late")
ax.set_xticks(range(0, len(mo), 2)); ax.set_xticklabels(mo.year_month[::2], rotation=45, ha="right"); ax.set_title("Late rate by purchase month"); ax.legend(); fig_save(f, "b2_late_month")
lt = tm[tm.days_vs_estimate > 0]
mow = mo[(mo.year_month >= COMPLETE_FROM) & (mo.year_month <= COMPLETE_TO)]
delay_bins = pd.cut(lt.days_vs_estimate, [0, 3, 7, 14, 1000], labels=["1-3 days", "4-7 days", "8-14 days", "15+ days"]).value_counts().sort_index().rename_axis("delay_bucket").reset_index(name="late_orders")
delay_bins["share_of_late"] = delay_bins.late_orders / delay_bins.late_orders.sum(); put(delay_bins, "delay_buckets")
res.update({"ontime_rate": float(V["k9_total"].ontime_rate[0]), "late_rate": float(V["k10_total"].late_rate[0]), "late_orders": int(V["k10_total"].late_orders[0]),
            "avg_delay_days": float(V["k11_total"].avg_delay_days[0]), "median_delay_days": float(lt.days_vs_estimate.median()),
            "late_rate_worst_month": mow.loc[mow.ontime_rate.idxmin(), "year_month"], "late_rate_worst_month_value": float(1 - mow.ontime_rate.min()),
            "avg_days_early_when_on_time": float(-tm[tm.days_vs_estimate <= 0].days_vs_estimate.mean())})
delay_bins
"""),
("md", "## B3 Cancellations by seller and state (K12)"),
("code", """
c12 = V["k12_state"].sort_values("cancel_rate", ascending=False); put(c12, "cancel_by_state")
cs = V["k12_seller"]; cs_big = cs[cs.orders >= 50].sort_values("cancel_rate", ascending=False).head(15); put(cs_big, "cancel_by_seller_top15_min50orders")
f, ax = plt.subplots(figsize=(9, 3.6)); ax.bar(c12.state, c12.cancel_rate * 100, color=CAT[0]); ax.set_ylabel("% of orders canceled"); ax.set_title("Cancellation rate by customer state"); fig_save(f, "b3_cancel_state")
stt = pd.read_csv(RES / "p1_order_statuses.csv")
res.update({"cancel_rate": float(V["k12_total"].cancel_rate[0]), "canceled_orders": int(V["k12_total"].canceled[0]), "all_orders": int(V["k12_total"].orders[0]),
            "unavailable_orders": int(stt[stt.order_status == "unavailable"].orders.iloc[0]), "cancel_state_max": c12.state.iloc[0], "cancel_state_max_rate": float(c12.cancel_rate.iloc[0]),
            "sellers_with_50plus_orders": int((cs.orders >= 50).sum()), "seller_cancel_max_rate_50plus": float(cs_big.cancel_rate.iloc[0])})
cs_big.head(8).round(4)
"""),
("md", "## B4 Sellers and states with most late deliveries (K10 K11)"),
("code", """
ks = V["k10_state"].sort_values("late_rate", ascending=False); put(ks, "late_by_state")
f, ax = plt.subplots(figsize=(9, 3.6)); ax.bar(ks.state, ks.late_rate * 100, color=LATE); ax.set_ylabel("% late"); ax.set_title("Late delivery rate by customer state (late)"); fig_save(f, "b4_late_state")
sl = V["k10_seller"].sort_values(["late_orders", "seller_id"], ascending=[False, True]); put(sl.head(15), "late_by_seller_top15_by_count")
slr = V["k10_seller"][V["k10_seller"].orders >= 50].sort_values("late_rate", ascending=False); put(slr.head(15), "late_by_seller_top15_by_rate_min50orders")
top10_late = sl.head(10).late_orders.sum() / sl.late_orders.sum()
res.update({"late_state_worst": ks.state.iloc[0], "late_state_worst_rate": float(ks.late_rate.iloc[0]), "late_state_best": ks.state.iloc[-1], "late_state_best_rate": float(ks.late_rate.iloc[-1]),
            "top3_late_states": list(ks.state.head(3)), "top10_sellers_late_order_share": float(top10_late), "worst_seller_late_orders": int(sl.late_orders.iloc[0]),
            "worst_seller_rate_50plus": float(slr.late_rate.iloc[0]), "sellers_50plus_orders_timed": int(len(slr))})
ks.head(6).round(4)
"""),
("md", "## C1 Review score and distribution (K13 K14)"),
("code", """
dist = put(V["k14_distribution"], "score_distribution")
f, ax = plt.subplots(figsize=(5.5, 3.6)); ax.bar(dist.review_score.astype(str), dist.share * 100, color=CAT[0]); ax.set_xlabel("review score"); ax.set_ylabel("% of reviewed orders"); ax.set_title("Review score distribution"); fig_save(f, "c1_score_dist")
rm = put(V["k13_monthly"], "score_by_month")
res.update({"avg_score": float(V["k13_total"].avg_score[0]), "reviews": int(V["k13_total"].reviews[0]), "low_share": float(V["k14_total"].low_share[0]),
            "five_star_share": float(dist[dist.review_score == 5].share.iloc[0]), "one_star_share": float(dist[dist.review_score == 1].share.iloc[0])})
dist.round(4)
"""),
("md", """## C2 Delivery delay vs review score (association only)
Population: delivered orders with a delivery date and a review. Spearman on days vs estimate (signed) and on delivery days; Mann-Whitney U late vs on-time with rank-biserial effect size."""),
("code", """
r = tm.merge(t["fact_reviews"][["order_id", "review_score"]], on="order_id")
rho_d, p_d = stats.spearmanr(r.days_vs_estimate.astype(float), r.review_score)
rho_t, p_t = stats.spearmanr(r.delivery_days, r.review_score)
late_s = r[r.days_vs_estimate > 0].review_score; on_s = r[r.days_vs_estimate <= 0].review_score
u, p_u = stats.mannwhitneyu(late_s, on_s, alternative="two-sided")
cles = u / (len(late_s) * len(on_s))   # P(late score > on-time score) + half ties
rbc = 2 * cles - 1                      # rank-biserial; negative means late orders score lower
boot = np.random.default_rng(42)
diffs = [boot.choice(on_s.values, len(on_s)).mean() - boot.choice(late_s.values, len(late_s)).mean() for _ in range(500)]
c2 = {"n": len(r), "spearman_days_vs_estimate_rho": rho_d, "spearman_days_vs_estimate_p": p_d, "spearman_delivery_days_rho": rho_t, "spearman_delivery_days_p": p_t,
      "late_n": len(late_s), "on_time_n": len(on_s), "late_mean_score": late_s.mean(), "on_time_mean_score": on_s.mean(), "late_median_score": late_s.median(), "on_time_median_score": on_s.median(),
      "mannwhitney_U": u, "mannwhitney_p": p_u, "p_note": "p-values of 0.0 underflow float precision, read as p < 1e-300", "rank_biserial_effect": rbc, "prob_late_score_higher_than_on_time": cles,
      "mean_score_gap_on_time_minus_late": on_s.mean() - late_s.mean(),
      "low_score_reviews_timed": int((r.review_score <= 2).sum()), "low_score_reviews_from_late": int((late_s <= 2).sum()),
      "late_share_of_low_scores": float((late_s <= 2).sum() / (r.review_score <= 2).sum()), "late_share_of_timed_reviews": len(late_s) / len(r), "gap_bootstrap_ci_low": float(np.percentile(diffs, 2.5)), "gap_bootstrap_ci_high": float(np.percentile(diffs, 97.5)),
      "note": "Association only: late deliveries also differ in category, seller, region and order size."}
save_json(c2, "eda_c2_delay_vs_score")
buckets = pd.read_csv(RES / "sql_delay_bucket_vs_review.csv"); put(buckets, "delay_bucket_vs_review")
f, ax = plt.subplots(figsize=(6, 3.6)); ax.bar(["on time", "late"], [on_s.mean(), late_s.mean()], color=[ON, LATE]); ax.set_ylim(0, 5); ax.set_ylabel("mean review score")
for i, v in enumerate([on_s.mean(), late_s.mean()]): ax.text(i, v + .08, f"{v:.2f}", ha="center")
ax.set_title("Mean review score by delivery outcome"); fig_save(f, "c2_score_outcome")
f, ax = plt.subplots(figsize=(8, 3.8)); bp = ax.boxplot([r[r.review_score == s].days_vs_estimate.clip(-40, 40) for s in range(1, 6)], tick_labels=list(range(1, 6)), patch_artist=True, showfliers=False)
for b in bp["boxes"]: b.set_facecolor(CAT[0]); b.set_alpha(.6)
ax.axhline(0, color=LATE, lw=.8); ax.set_xlabel("review score"); ax.set_ylabel("days vs estimate (negative = early)"); ax.set_title("Delay vs review score"); fig_save(f, "c2_delay_boxplot")
f, ax = plt.subplots(figsize=(8, 3.6)); ax.bar(buckets.delay_bucket.str[3:], buckets.avg_score, color=[ON, ON, ON, LATE, LATE, LATE]); ax.set_ylabel("mean score"); ax.set_title("Mean score by delivery-delay bucket"); plt.setp(ax.get_xticklabels(), rotation=25, ha="right"); fig_save(f, "c2_bucket_scores")
pd.Series(c2)
"""),
("md", "## C3 Repeat purchase (K15)"),
("code", """
k15 = V["k15_total"]; put(k15, "repeat_rate")
dl = fo[fo.order_status == "delivered"].sort_values(["customer_unique_id", "purchase_ts", "order_id"])
first = dl.groupby("customer_unique_id").head(1).copy(); n_orders = dl.groupby("customer_unique_id").size()
first["repeat"] = first.customer_unique_id.map(n_orders) >= 2
first["first_order_outcome"] = np.where(first.days_vs_estimate.isna(), "no delivery date", np.where(first.days_vs_estimate > 0, "late", "on_time"))
fr = first.groupby("first_order_outcome").agg(customers=("repeat", "size"), repeaters=("repeat", "sum")).reset_index(); fr["repeat_rate"] = fr.repeaters / fr.customers; put(fr, "repeat_by_first_order_outcome")
nr = pd.read_csv(RES / "sql_new_vs_repeat_by_month.csv"); put(nr, "new_vs_repeat_by_month")
f, ax = plt.subplots(figsize=(9, 3.6)); ax.bar(nr.year_month, nr.new_customer_orders, color=CAT[0], label="new customers"); ax.bar(nr.year_month, nr.repeat_customer_orders, bottom=nr.new_customer_orders, color=CAT[1], label="returning customers")
ax.set_xticks(range(0, len(nr), 2)); ax.set_xticklabels(nr.year_month[::2], rotation=45, ha="right"); ax.legend(); ax.set_ylabel("delivered orders"); ax.set_title("Orders from new vs returning customers"); fig_save(f, "c3_new_repeat")
res.update({"repeat_rate": float(k15.repeat_rate[0]), "customers_1plus": int(k15.customers_1plus[0]), "customers_2plus": int(k15.customers_2plus[0]),
            "repeat_rate_first_on_time": float(fr[fr.first_order_outcome == "on_time"].repeat_rate.iloc[0]), "repeat_rate_first_late": float(fr[fr.first_order_outcome == "late"].repeat_rate.iloc[0])})
fr
"""),
("md", "## C4 RFM segments (K16)"),
("code", """
seg = V["k16_segments"].sort_values("customers", ascending=False); seg["customer_share"] = seg.customers / seg.customers.sum(); seg["revenue_share"] = seg.revenue / seg.revenue.sum(); put(seg, "rfm_segments")
rf = rfm = kpis.rfm(t); rf.to_csv(RES / "rfm_customer.csv", index=False)
f, ax = plt.subplots(figsize=(8, 3.6)); ax.barh(seg.segment[::-1], seg.customers[::-1], color=CAT[0]); ax.set_xlabel("customers"); ax.set_title("RFM segment sizes"); fig_save(f, "c4_rfm_sizes")
hm = rf.pivot_table(index="r_score", columns="f_bucket", values="customer_unique_id", aggfunc="count", fill_value=0).sort_index(ascending=False); put(hm.reset_index(), "rfm_recency_frequency_heatmap")
f, ax = plt.subplots(figsize=(5, 4)); im = ax.imshow(hm.values, cmap="Blues"); ax.set_xticks(range(hm.shape[1])); ax.set_xticklabels(hm.columns); ax.set_yticks(range(hm.shape[0])); ax.set_yticklabels(hm.index)
for i in range(hm.shape[0]):
    for j in range(hm.shape[1]): ax.text(j, i, f"{hm.values[i, j]:,}", ha="center", va="center", fontsize=8, color="white" if hm.values[i, j] > hm.values.max() / 2 else "black")
ax.set_xlabel("frequency bucket"); ax.set_ylabel("recency score (5 = most recent)"); ax.set_title("Customers by recency and frequency"); ax.grid(False); fig_save(f, "c4_rfm_heatmap")
sg = seg.set_index("segment")
res.update({"rfm_customers": int(seg.customers.sum()), "segment_customers": sg.customers.to_dict(), "segment_revenue_share": sg.revenue_share.round(4).to_dict()})
seg.round(4)
"""),
("md", "## C5 Satisfaction by region and category (K17)"),
("code", """
k17s = V["k17_state"].sort_values("avg_score"); put(k17s, "score_by_state")
f, ax = plt.subplots(figsize=(9, 3.6)); ax.bar(k17s.state, k17s.avg_score, color=CAT[0]); ax.set_ylim(3, 4.6); ax.set_ylabel("mean review score"); ax.set_title("Mean review score by customer state (axis starts at 3)"); fig_save(f, "c5_state_score")
k17c = V["k17_category"]; k17c = k17c[k17c.reviews >= 200].sort_values("avg_score"); put(k17c.head(10), "lowest_scoring_categories_min200")
f, ax = plt.subplots(figsize=(8, 4)); h = k17c.head(10).iloc[::-1]; ax.barh(h.category, h.avg_score, color=CAT[0]); ax.set_xlim(3, 4.6); ax.set_xlabel("mean review score (axis starts at 3)"); ax.set_title("Lowest-scoring categories (200+ reviews)"); fig_save(f, "c5_category_score")
big = k17s[k17s.reviews >= 500]
res.update({"state_score_min": k17s.state.iloc[0], "state_score_min_value": float(k17s.avg_score.iloc[0]), "state_score_max": k17s.state.iloc[-1], "state_score_max_value": float(k17s.avg_score.iloc[-1]),
            "state_min_reviews": int(k17s.reviews.iloc[0]), "big_states_min": big.state.iloc[0], "big_states_min_value": float(big.avg_score.iloc[0]),
            "lowest_category": k17c.category.iloc[0], "lowest_category_score": float(k17c.avg_score.iloc[0]), "lowest_category_reviews": int(k17c.reviews.iloc[0])})
k17c.head(6).round(3)
"""),
("code", """
rv_state = V["k17_state"].merge(V["k10_state"][["state", "late_rate"]], on="state")
rho_s, p_s = stats.spearmanr(rv_state.late_rate, rv_state.avg_score)
res["state_late_rate_vs_score_spearman"] = float(rho_s); res["state_late_rate_vs_score_p"] = float(p_s); res["states_compared"] = len(rv_state)
save_json({k: (v.item() if hasattr(v, "item") else v) for k, v in res.items()}, "eda_summary")
pd.Series(res).head(80)
"""),
]
build(str(__import__("pathlib").Path(__file__).parents[1] / "notebooks" / "03_eda_analysis.ipynb"), cells)
