"""Generates reports/business_insights.md, recommendations.md, executive_summary.md (and README.md) from saved result files.

Every number goes through a formatter that records (text, source) in reports/results/number_trace.csv;
scripts/check_numbers.py then fails if a report contains a number that is not in the trace.
"""
import csv
import json

import pandas as pd

from common import RES, ROOT

TRACE = []


def reg(text, src):
    TRACE.append((text, src))
    return text


def J(name):
    return json.loads((RES / f"{name}.json").read_text())


def C(name):
    return pd.read_csv(RES / f"{name}.csv")


E, C2 = J("eda_summary"), J("eda_c2_delay_vs_score")
REC = J("reconciliation_summary")


def n0(v, src):
    return reg(f"{v:,.0f}", src)


def d1(v, src):
    return reg(f"{v:,.1f}", src)


def d2(v, src):
    return reg(f"{v:,.2f}", src)


def d3(v, src):
    return reg(f"{v:.3f}", src)


def pc(v, src, nd=1):
    return reg(f"{v * 100:.{nd}f}%", src)


def pcv(v, src, nd=1):
    """Percentage value already on a 0-100 scale."""
    return reg(f"{v:.{nd}f}%", src)


def mm(v, src):
    return reg(f"R$ {v / 1e6:,.2f} M", src)


def S(s, src):
    return reg(str(s), src)


def table(df, src, fmts=None, rename=None):
    fmts = fmts or {}
    cols = list(df.columns)
    head = [(rename or {}).get(c, c) for c in cols]
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for _, r in df.iterrows():
        cells = []
        for c in cols:
            v = r[c]
            f = fmts.get(c)
            if f == "n0": cells.append(n0(v, src))
            elif f == "d1": cells.append(d1(v, src))
            elif f == "d2": cells.append(d2(v, src))
            elif f == "d3": cells.append(d3(v, src))
            elif f == "pc": cells.append(pc(v, src))
            elif f == "pcv": cells.append(pcv(v, src))
            else: cells.append(S(v, src))
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out)


# ---------- loaded results ----------
seg = C("eda_rfm_segments").set_index("segment")
late_state = C("eda_late_by_state"); late_state = late_state[late_state.orders >= 300]
delay_b = C("sql_delay_bucket_vs_review")
rep = C("eda_repeat_by_first_order_outcome").set_index("first_order_outcome")
d2s = C("sql_days_between_first_and_second_order").iloc[0]
s80 = C("sql_sellers_for_80pct_revenue").iloc[0]
canc = C("sql_cancellations_by_stage")
lead = C("sql_estimate_vs_actual_lead_time").set_index("state")
pay = C("sql_payment_mix").set_index("payment_type")
pvp = C("sql_payment_vs_price_variance").set_index("variance_class")
pr1 = C("p1_payment_vs_price").set_index("metric").value
cat_low = C("eda_lowest_scoring_categories_min200")
st_score = C("eda_score_by_state").set_index("state")
st_late = C("eda_late_by_state").set_index("state")
st_days = C("eda_delivery_days_by_state").set_index("state")
st_rev = C("eda_state_share").set_index("state")
cat_top = C("eda_category_share")
freight = C("sql_freight_share_by_state").iloc[0]
cohort = C("sql_first_order_cohort_repeat")
cancel_seller = C("eda_cancel_by_seller_top15_min50orders").iloc[0]
risk = C("sql_seller_risk_scorecard").iloc[0]
checks = C("p2_validation_checks")
rj = C("sql_state_scorecard").set_index("state").loc["RJ"]
stat = C("p1_order_statuses").set_index("order_status")
bk = delay_b.set_index("delay_bucket")
late_b = bk.loc["6: 8+ days late"]; early_b = bk.loc["1: 10+ days early"]; b45 = bk.loc["5: 4-7 days late"]

# ---------- business_insights.md ----------
sE = "eda_summary.json"
f1 = f"""## 1. Growth is real but flattened in 2018

- **What the data shows:** Delivered revenue is {mm(E['revenue'], sE + ':revenue')} over {n0(E['orders'], sE + ':orders')} orders (AOV R$ {d2(E['aov'], sE + ':aov')}). January to August 2018 revenue is {pc(E['yoy_jan_aug_growth'], sE + ':yoy_jan_aug_growth', 0)} above the same months of 2017, but the median month-over-month growth in 2018 is only {pc(E['mom_2018_median'], sE + ':mom_2018_median')} against {pc(E['mom_median'], sE + ':mom_median')} for the full complete-month window. The peak month is {S(E['peak_month'], sE + ':peak_month')} at {mm(E['peak_revenue'], sE + ':peak_revenue')}.
- **Supporting KPI:** K1, K2, K3, K4 (K4 only for complete months, see docs/kpi_definitions.md). AOV stayed between R$ {d2(E['aov_min_in_window'], sE + ':aov_min_in_window')} and R$ {d2(E['aov_max_in_window'], sE + ':aov_max_in_window')}, so growth came from order count rather than basket size.
- **Why it matters:** the early-2017 ramp-up inflates the headline growth; the current run rate is close to flat.
- **Action:** treat 2018 as a plateau when planning; set acquisition and retention targets from the 2018 run rate, not the 2017 ramp. The data does not explain the {S(E['peak_month'], sE + ':peak_month')} peak, so do not attribute it to a campaign without checking marketing records.
- **Metric to monitor:** K4 monthly MoM growth and K2 monthly orders.
- **Source:** reports/results/eda_monthly_revenue_orders_aov.csv, eda_mom_growth.csv, eda_summary.json."""

f2 = f"""## 2. Late delivery is strongly associated with unhappy customers

- **What the data shows:** delivered orders that arrived after the estimated date average a review score of {d2(C2['late_mean_score'], 'eda_c2_delay_vs_score.json:late_mean_score')} against {d2(C2['on_time_mean_score'], 'eda_c2_delay_vs_score.json:on_time_mean_score')} for on-time orders (n = {n0(C2['late_n'], 'eda_c2_delay_vs_score.json:late_n')} late, {n0(C2['on_time_n'], 'eda_c2_delay_vs_score.json:on_time_n')} on time; bootstrap interval for the gap {d2(C2['gap_bootstrap_ci_low'], 'eda_c2_delay_vs_score.json:gap_bootstrap_ci_low')} to {d2(C2['gap_bootstrap_ci_high'], 'eda_c2_delay_vs_score.json:gap_bootstrap_ci_high')}). Orders 8 or more days late have an average score of {d2(late_b.avg_score, 'sql_delay_bucket_vs_review.csv')} and {pcv(late_b.low_score_pct, 'sql_delay_bucket_vs_review.csv')} of them score 1 or 2, versus {pcv(early_b.low_score_pct, 'sql_delay_bucket_vs_review.csv')} for orders 10 or more days early.
- **Statistics:** Spearman rho between days versus estimate and score is {d3(C2['spearman_days_vs_estimate_rho'], 'eda_c2_delay_vs_score.json:spearman_days_vs_estimate_rho')} and between delivery days and score {d3(C2['spearman_delivery_days_rho'], 'eda_c2_delay_vs_score.json:spearman_delivery_days_rho')} (p below 1e-300 for both, n = {n0(C2['n'], 'eda_c2_delay_vs_score.json:n')}). Mann-Whitney late vs on-time has a rank-biserial effect of {d3(C2['rank_biserial_effect'], 'eda_c2_delay_vs_score.json:rank_biserial_effect')}; the probability that a random late order scores higher than a random on-time order is {pc(C2['prob_late_score_higher_than_on_time'], 'eda_c2_delay_vs_score.json:prob_late_score_higher_than_on_time')}.
- **Caveat:** this is association, not causation. Late orders also differ by region, seller and category, and a review may reflect the product rather than the courier.
- **Supporting KPI:** K10, K11, K13 (C2).
- **Why it matters:** only {pc(E['late_rate'], sE + ':late_rate')} of timed deliveries are late ({pc(C2['late_share_of_timed_reviews'], 'eda_c2_delay_vs_score.json:late_share_of_timed_reviews')} of reviewed timed deliveries) yet they account for {pc(C2['late_share_of_low_scores'], 'eda_c2_delay_vs_score.json:late_share_of_low_scores')} of the 1 and 2 star reviews among those orders (association), so late delivery is a concentrated and visible place to look for satisfaction gains.
- **Action:** target the long-late tail first (late orders average {d1(E['avg_delay_days'], sE + ':avg_delay_days')} days late, {pc(C("eda_delay_buckets").set_index('delay_bucket').share_of_late['15+ days'], 'eda_delay_buckets.csv', 0)} of late orders are 15 or more days late), and proactively message customers whose order will miss the estimate.
- **Metric to monitor:** K10 late rate and K13 average score split by on-time and late (Power BI page 3).
- **Source:** reports/results/eda_c2_delay_vs_score.json, sql_delay_bucket_vs_review.csv, eda_delay_buckets.csv."""

f3 = f"""## 3. Lateness and slow delivery are regional problems

- **What the data shows:** the late rate is {pc(E['late_state_worst_rate'], sE + ':late_state_worst_rate')} in {S(E['late_state_worst'], sE + ':late_state_worst')}, {pc(st_late.late_rate['MA'], 'eda_late_by_state.csv')} in MA and {pc(st_late.late_rate['SE'], 'eda_late_by_state.csv')} in SE (the three worst states with 300 or more timed orders), against {pc(st_late.late_rate['SP'], 'eda_late_by_state.csv')} in SP. Average delivery time is {d1(E['sp_avg_days'], sE + ':sp_avg_days')} days in SP and {d1(E['slowest_state_days'], sE + ':slowest_state_days')} days in {S(E['slowest_state'], sE + ':slowest_state')} (the slowest state, with few orders: see eda_delivery_days_by_state.csv). Freight is heaviest in the same state: {S(freight.state, 'sql_freight_share_by_state.csv')} pays {pcv(freight.freight_pct_of_price, 'sql_freight_share_by_state.csv')} of the product price in freight.
- **Estimates are padded on average but not where it counts:** on-time orders arrive {d1(E['avg_days_early_when_on_time'], sE + ':avg_days_early_when_on_time')} days early on average, and in {S('AL', 'sql_estimate_vs_actual_lead_time.csv')} the promise is {d1(lead.avg_promised_days['AL'], 'sql_estimate_vs_actual_lead_time.csv')} days against {d1(lead.avg_actual_days['AL'], 'sql_estimate_vs_actual_lead_time.csv')} actual, yet {pc(st_late.late_rate['AL'], 'eda_late_by_state.csv')} of orders there still miss it. The spread, not the average, is the problem.
- **Supporting KPI:** K8, K9, K10, K11 by customer state (B1, B4).
- **Why it matters:** promising more days does not fix late orders when the variance is the issue, and long estimates may cost conversion (not measurable here).
- **Action:** set estimates per state from the delivery-time distribution (a percentile, not the mean), and open a carrier review for the worst states.
- **Metric to monitor:** K10 by state weekly; the gap between promised and actual days.
- **Source:** reports/results/eda_late_by_state.csv, eda_delivery_days_by_state.csv, sql_estimate_vs_actual_lead_time.csv, sql_freight_share_by_state.csv."""

f4 = f"""## 4. Demand is concentrated in three states and ten categories; sellers are not

- **What the data shows:** {S(E['top_state'], sE + ':top_state')} alone is {pc(E['top_state_share'], sE + ':top_state_share')} of revenue and SP, RJ and MG together are {pc(E['top3_state_share'], sE + ':top3_state_share')}. The top 10 of {n0(E['categories'], sE + ':categories')} categories hold {pc(E['top10_category_share'], sE + ':top10_category_share')} of revenue, led by {S(E['top_category'], sE + ':top_category')} at {pc(E['top_category_share'], sE + ':top_category_share')}. Sellers are far less concentrated: the top 10 sellers hold {pc(E['top10_seller_share'], sE + ':top10_seller_share')} and it takes {n0(s80.sellers_for_80pct, 'sql_sellers_for_80pct_revenue.csv')} of {n0(s80.active_sellers, 'sql_sellers_for_80pct_revenue.csv')} sellers ({pc(s80.share_of_sellers, 'sql_sellers_for_80pct_revenue.csv')}) to reach 80% of revenue.
- **Supporting KPI:** K5, K6, K7 (A3, A4, A5).
- **Why it matters:** the marketplace does not depend on any single seller (the largest is {pc(E['top_seller_share'], sE + ':top_seller_share')} of revenue), but it depends on one region for demand; any logistics problem in the south-east hits most revenue.
- **Action:** protect SP, RJ and MG service levels first; treat growth in other states as an acquisition and logistics project, using finding 3.
- **Metric to monitor:** K6 share of the top 3 states; K7 top-10 share.
- **Source:** reports/results/eda_state_share.csv, eda_category_share.csv, eda_seller_top50.csv, sql_sellers_for_80pct_revenue.csv."""

f5 = f"""## 5. Almost nobody comes back, and the biggest segment by revenue has not returned

- **What the data shows:** the repeat purchase rate is {pc(E['repeat_rate'], sE + ':repeat_rate')} ({n0(E['customers_2plus'], sE + ':customers_2plus')} of {n0(E['customers_1plus'], sE + ':customers_1plus')} customers). Repeat customers wait {d1(d2s.avg_days_to_second, 'sql_days_between_first_and_second_order.csv')} days on average (median {d1(d2s.median_days_to_second, 'sql_days_between_first_and_second_order.csv')}) for the second order, and {n0(d2s.same_day_second_orders, 'sql_days_between_first_and_second_order.csv')} of those second orders are placed the same day, which looks like basket splitting rather than loyalty. Customers whose first order was late repeat at {pc(rep.repeat_rate['late'], 'eda_repeat_by_first_order_outcome.csv', 2)} against {pc(rep.repeat_rate['on_time'], 'eda_repeat_by_first_order_outcome.csv', 2)} after an on-time first order (descriptive; the difference is small and not tested).
- **RFM view (K16):** {S('At-Risk High-Value', 'eda_rfm_segments.csv')} customers (single purchase, older, high spend) number {n0(seg.customers['At-Risk High-Value'], 'eda_rfm_segments.csv')} and hold {pc(seg.revenue_share['At-Risk High-Value'], 'eda_rfm_segments.csv')} of revenue; {S('Recent High-Value', 'eda_rfm_segments.csv')} hold {pc(seg.revenue_share['Recent High-Value'], 'eda_rfm_segments.csv')}. {S('Champions', 'eda_rfm_segments.csv')} are only {n0(seg.customers['Champions'], 'eda_rfm_segments.csv')} customers and {pc(seg.revenue_share['Champions'], 'eda_rfm_segments.csv')} of revenue.
- **Supporting KPI:** K15, K16 (C3, C4).
- **Why it matters:** revenue depends on continuous new-customer acquisition; a small lift in repeat rate is large relative to the {pc(E['repeat_rate'], sE + ':repeat_rate')} base.
- **Action:** run a second-purchase campaign aimed at the At-Risk High-Value and Recent High-Value segments, and test it against a holdout group so the effect can be measured.
- **Metric to monitor:** K15 repeat rate; the size of the At-Risk High-Value segment; days to second order.
- **Source:** reports/results/eda_repeat_rate.csv, eda_rfm_segments.csv, eda_repeat_by_first_order_outcome.csv, sql_days_between_first_and_second_order.csv, sql_first_order_cohort_repeat.csv."""

f6 = f"""## 6. Cancellations are rare; unavailable orders are as large as cancellations

- **What the data shows:** the cancellation rate is {pc(E['cancel_rate'], sE + ':cancel_rate', 2)} ({n0(E['canceled_orders'], sE + ':canceled_orders')} of {n0(E['all_orders'], sE + ':all_orders')} orders), and a further {n0(E['unavailable_orders'], sE + ':unavailable_orders')} orders have status unavailable, which is not counted as cancelled (decision on order statuses). Of cancelled orders, {n0(canc.set_index('stage').canceled_orders['approved, not handed to carrier'], 'sql_cancellations_by_stage.csv')} were approved but never reached the carrier. Among {n0(E['sellers_with_50plus_orders'], sE + ':sellers_with_50plus_orders')} sellers with 50 or more orders the highest seller cancellation rate is {pc(E['seller_cancel_max_rate_50plus'], sE + ':seller_cancel_max_rate_50plus')}.
- **Supporting KPI:** K12 (B3).
- **Why it matters:** the rate is low enough that it is not a priority on its own, but the stage split points to stock or fulfilment failures after approval.
- **Action:** review the sellers at the top of the cancellation list and track unavailable alongside cancelled as one stock-failure metric.
- **Metric to monitor:** K12 plus the unavailable count, by seller (Power BI page 2).
- **Source:** reports/results/eda_cancel_by_seller_top15_min50orders.csv, eda_cancel_by_state.csv, sql_cancellations_by_stage.csv, p1_order_statuses.csv."""

f7 = f"""## 7. Satisfaction gaps follow the late-delivery map

- **What the data shows:** the average review score is {d2(E['avg_score'], sE + ':avg_score')} and {pc(E['low_share'], sE + ':low_share')} of reviewed orders score 1 or 2 (K13, K14). Across the {n0(E['states_compared'], sE + ':states_compared')} states, state late rate and state average score have a Spearman correlation of {d2(E['state_late_rate_vs_score_spearman'], sE + ':state_late_rate_vs_score_spearman')}. Among states with 500 or more reviews the lowest is {S(E['big_states_min'], sE + ':big_states_min')} at {d2(E['big_states_min_value'], sE + ':big_states_min_value')}; the lowest category with 200 or more reviews is {S(E['lowest_category'], sE + ':lowest_category')} at {d2(E['lowest_category_score'], sE + ':lowest_category_score')} ({n0(E['lowest_category_reviews'], sE + ':lowest_category_reviews')} reviews).
- **Caveat:** a correlation across {n0(E['states_compared'], sE + ':states_compared')} states is an ecological association; it does not show that lateness causes the state gaps. {S(E['state_score_min'], sE + ':state_score_min')} has the lowest score ({d2(E['state_score_min_value'], sE + ':state_score_min_value')}) but only {n0(E['state_min_reviews'], sE + ':state_min_reviews')} reviews.
- **Supporting KPI:** K13, K14, K17 (C5).
- **Why it matters:** category and state scores identify where product and logistics fixes pay off first.
- **Action:** review {S(E['lowest_category'], sE + ':lowest_category')} listings (product quality or delivery of bulky goods) and pair state-level service fixes with finding 3.
- **Metric to monitor:** K17 by state with review counts, K13 by category.
- **Source:** reports/results/eda_score_by_state.csv, eda_lowest_scoring_categories_min200.csv, eda_summary.json."""

f8 = f"""## 8. Revenue is item price; payments are higher and not a revenue measure

- **What the data shows:** for orders with items, total payments are {mm(pr1['sum paid (same orders)'], 'p1_payment_vs_price.csv')} against {mm(pr1['sum price (all orders with items)'], 'p1_payment_vs_price.csv')} of item price (the gap is mostly freight, which is excluded from K1). After adding freight, {n0(pvp.orders['matches price+freight'], 'sql_payment_vs_price_variance.csv')} orders match within one centavo and {n0(pvp.orders['paid more than price+freight'] + pvp.orders['paid less than price+freight'], 'sql_payment_vs_price_variance.csv')} do not. Credit card is {pcv(pay.value_pct['credit_card'], 'sql_payment_mix.csv')} of payment value and averages {d2(pay.avg_installments['credit_card'], 'sql_payment_mix.csv')} instalments; boleto is {pcv(pay.value_pct['boleto'], 'sql_payment_mix.csv')}.
- **Supporting KPI:** K1 definition (R2).
- **Why it matters:** revenue computed from payments would overstate K1 and double count orders with several payment rows; the data quality report shows the same join inflates revenue when payments are not aggregated first.
- **Action:** keep K1 on item price in every tool and reconcile it monthly against finance if payment totals are used elsewhere.
- **Metric to monitor:** payment variance count (data checks in the Excel workbook).
- **Source:** reports/results/p1_payment_vs_price.csv, sql_payment_vs_price_variance.csv, sql_payment_mix.csv, p2_revenue_join_checks.csv."""

insights = f"""# Business insights

Marketplace operations and customer experience on the Olist dataset (purchases from {S('2016-09', 'p1_monthly_orders.csv')} to {S('2018-10', 'p1_monthly_orders.csv')}). All numbers are produced by code that ran (notebooks and SQL) and are saved under reports/results/; the Source line of each finding names the files. Statistical findings are associations only. KPI definitions: docs/kpi_definitions.md. The Python, SQL and DAX replica agree on every KPI ({n0(REC['columns_compared'], 'reconciliation_summary.json:columns_compared')} compared columns, {n0(REC['differences'], 'reconciliation_summary.json:differences')} differences).

{f1}

{f2}

{f3}

{f4}

{f5}

{f6}

{f7}

{f8}
"""
(ROOT / "reports" / "business_insights.md").write_text(insights)

# ---------- recommendations.md ----------
recs = f"""# Recommendations

Ordered by expected impact. Each links to a finding in business_insights.md and names the metric that tells you whether it worked. Recommendations are hypotheses from associations in the data; run them as tests where possible.

| # | Recommendation | Finding | Expected effect | Owner (suggested) | Metric | Starting point |
|---|---|---|---|---|---|---|
| 1 | Cut very late deliveries: alert customers and sellers when an order will miss the estimate, and escalate orders late by more than a week | 2 | Fewer 1-2 star reviews | Logistics | K10, K11, K13 (late) | K10 {pc(E['late_rate'], sE + ':late_rate')}, K11 {d1(E['avg_delay_days'], sE + ':avg_delay_days')} days |
| 2 | Set delivery estimates per state from the delivery-time distribution, not an average, starting with the worst late-rate states | 3 | Fewer broken promises without padding the best states | Logistics, product | K10 by state; promised vs actual days | Worst state {S(E['late_state_worst'], sE + ':late_state_worst')} at {pc(E['late_state_worst_rate'], sE + ':late_state_worst_rate')} |
| 3 | Second-purchase campaign for At-Risk High-Value and Recent High-Value customers, with a holdout group | 5 | Higher repeat rate | Marketing, CRM | K15, segment sizes | K15 {pc(E['repeat_rate'], sE + ':repeat_rate')} |
| 4 | Protect service levels in SP, RJ and MG before pushing growth elsewhere; plan other states as a logistics project | 3, 4 | Reduce revenue risk from one region | Operations | K6 top-3 share, K10 by state | Top 3 states {pc(E['top3_state_share'], sE + ':top3_state_share')} of revenue |
| 5 | Treat unavailable plus cancelled as one stock-failure metric; review the highest-cancelling sellers | 6 | Fewer lost orders | Seller management | K12 plus unavailable count | K12 {pc(E['cancel_rate'], sE + ':cancel_rate', 2)}; unavailable {n0(E['unavailable_orders'], sE + ':unavailable_orders')} |
| 6 | Review {S(E['lowest_category'], sE + ':lowest_category')} listings and the lowest-scoring states with enough reviews | 7 | Higher K13 where it is lowest | Category management | K17 by state, K13 by category | {S(E['lowest_category'], sE + ':lowest_category')} at {d2(E['lowest_category_score'], sE + ':lowest_category_score')} |
| 7 | Plan 2018 targets on the current run rate, not the 2017 ramp | 1 | Realistic goals | Finance, strategy | K4, K2 | 2018 median MoM {pc(E['mom_2018_median'], sE + ':mom_2018_median')} |
| 8 | Keep K1 on item price everywhere; reconcile against finance if payment totals are reported | 8 | No double counting | Analytics | Data checks, reconciliation table | {n0(REC['differences'], 'reconciliation_summary.json:differences')} differences today |

## What this analysis cannot tell you

- Causes: late delivery and low scores move together, but sellers, categories and regions overlap with both.
- Marketing and pricing effects: the dataset has no campaign, price-history or traffic data.
- Anything after {S('2018-10', 'p1_monthly_orders.csv')}: the extract ends there, and months outside the K4 window are partial.
"""
(ROOT / "reports" / "recommendations.md").write_text(recs)

# ---------- executive_summary.md ----------
exe = f"""# Executive summary

**Marketplace operations and customer experience, Olist dataset.** Revenue is healthy and diversified across sellers, but growth has flattened, customers rarely return, and late deliveries are strongly associated with low reviews.

## Headline numbers

| KPI | Value |
|---|---|
| K1 Revenue (delivered orders, item price) | {mm(E['revenue'], sE + ':revenue')} |
| K2 Delivered orders | {n0(E['orders'], sE + ':orders')} |
| K3 Average order value | R$ {d2(E['aov'], sE + ':aov')} |
| K9 On-time rate | {pc(E['ontime_rate'], sE + ':ontime_rate')} |
| K8 Average delivery time | {d1(E['avg_delivery_days'], sE + ':avg_delivery_days')} days (median {d1(E['median_delivery_days'], sE + ':median_delivery_days')}) |
| K12 Cancellation rate | {pc(E['cancel_rate'], sE + ':cancel_rate', 2)} |
| K13 Average review score | {d2(E['avg_score'], sE + ':avg_score')} ({pc(E['low_share'], sE + ':low_share')} score 1 or 2) |
| K15 Repeat purchase rate | {pc(E['repeat_rate'], sE + ':repeat_rate')} |

## What to know

1. **Growth has plateaued.** Jan-Aug 2018 revenue is {pc(E['yoy_jan_aug_growth'], sE + ':yoy_jan_aug_growth', 0)} above the same months of 2017, yet median monthly growth in 2018 is {pc(E['mom_2018_median'], sE + ':mom_2018_median')}.
2. **Late delivery tracks low reviews.** Late orders average {d2(C2['late_mean_score'], 'eda_c2_delay_vs_score.json:late_mean_score')} stars versus {d2(C2['on_time_mean_score'], 'eda_c2_delay_vs_score.json:on_time_mean_score')} for on-time orders (association, not proof of cause). Late orders are {pc(C2['late_share_of_timed_reviews'], 'eda_c2_delay_vs_score.json:late_share_of_timed_reviews')} of reviewed timed deliveries but {pc(C2['late_share_of_low_scores'], 'eda_c2_delay_vs_score.json:late_share_of_low_scores')} of the 1 and 2 star reviews among them, so the problem is narrow.
3. **Lateness is regional.** {S(E['late_state_worst'], sE + ':late_state_worst')} is late {pc(E['late_state_worst_rate'], sE + ':late_state_worst_rate')} of the time against {pc(st_late.late_rate['SP'], 'eda_late_by_state.csv')} in SP.
4. **Demand is concentrated, supply is not.** Three states are {pc(E['top3_state_share'], sE + ':top3_state_share')} of revenue; the top 10 sellers are {pc(E['top10_seller_share'], sE + ':top10_seller_share')}.
5. **Customers rarely return.** {pc(E['repeat_rate'], sE + ':repeat_rate')} repeat; the At-Risk High-Value segment ({n0(seg.customers['At-Risk High-Value'], 'eda_rfm_segments.csv')} customers) holds {pc(seg.revenue_share['At-Risk High-Value'], 'eda_rfm_segments.csv')} of revenue.

## What we recommend

Cut very late deliveries and set per-state estimates, run a measured second-purchase campaign, and protect service in the three core states. Details and metrics are in recommendations.md.

## How far to trust this

The Python, SQL and DAX-replica numbers agree on {n0(REC['columns_compared'], 'reconciliation_summary.json:columns_compared')} compared columns with {n0(REC['differences'], 'reconciliation_summary.json:differences')} differences, and {n0(len(checks), 'p2_validation_checks.csv')} cleaning checks pass. Review-score links are associations. Data ends in {S('2018-10', 'p1_monthly_orders.csv')}; the first and last months are partial and excluded from growth rates.
"""
(ROOT / "reports" / "executive_summary.md").write_text(exe)


# ---------- README.md ----------
readme = f"""# E-Commerce Marketplace Operations & Customer Experience Analytics

An end-to-end analytics project on the Olist Brazilian e-commerce dataset: cleaning to a star schema, a PostgreSQL layer, Python analysis, Excel validation, and Power BI assets, with one KPI definition reconciled across Python, SQL and DAX.

## Overview

| | |
|---|---|
| Data | Olist public dataset, orders from {S('2016-09', 'p1_monthly_orders.csv')} to {S('2018-10', 'p1_monthly_orders.csv')}, nine CSV files, {n0(C('p1_row_counts').set_index('table').rows['orders'], 'p1_row_counts.csv')} orders |
| Tools | Python (pandas, SciPy, matplotlib), PostgreSQL 16, Excel (xlsxwriter, XLOOKUP), Power BI (DAX) |
| Scope | Frozen in [docs/scope_v1.md](docs/scope_v1.md); every decision is in the Decision Graph (.decisions/) |
| Verification | {n0(REC['columns_compared'], 'reconciliation_summary.json:columns_compared')} KPI columns compared across Python, SQL and a DAX replica, {n0(REC['differences'], 'reconciliation_summary.json:differences')} differences ([reports/results/reconciliation.csv](reports/results/reconciliation.csv)) |

## Business problem

A marketplace operations lead needs to know how revenue is trending, where delivery fails, and whether delivery failures cost customer satisfaction, using only the order, item, payment, review, customer and seller tables. Questions A1 to C5 below were frozen before any analysis.

## Dataset

Brazilian E-Commerce Public Dataset by Olist: https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce. The nine CSVs are not committed (data/raw is gitignored); download and unzip them into data/raw/.

## Stack

| Layer | Tool |
|---|---|
| Cleaning and EDA | Python 3.12, pandas, SciPy (Spearman, Mann-Whitney only; no ML), matplotlib, Jupyter |
| Warehouse | PostgreSQL 16 (local database olist) |
| Validation | Excel workbook with SUMIFS, XLOOKUP, data checks and pivots, recalculated and checked in Microsoft Excel (COM) or LibreOffice |
| BI | Power BI project (PBIP: TMDL semantic model + PBIR report) generated from the DAX source, schema-validated, and checked by DAX queries inside Power BI Desktop |
| Tests and governance | pytest, SQL header check, number-trace check, decigraph |

## Architecture

~~~mermaid
flowchart LR
    RAW[data/raw 9 CSVs] --> N1[01_exploration]
    RAW --> N2[02_cleaning]
    N2 --> STAR[data/processed star schema]
    STAR --> PG[(PostgreSQL olist)]
    PG --> SQL[sql/kpi_queries.sql and business_analysis.sql]
    STAR --> PY[scripts/kpis.py]
    STAR --> PBI[powerbi/data CSVs]
    PBI --> DAX[DAX measures and Python replica]
    SQL --> REC{{reconcile.py}}
    PY --> REC
    DAX --> REC
    STAR --> XL[Excel workbook]
    PY --> N3[03_eda_analysis]
    REC --> REP[reports and README]
    N3 --> REP
~~~

Schema diagram: [docs/schema_diagram.md](docs/schema_diagram.md) (Mermaid source and PNG). Data dictionary: [docs/data_dictionary.md](docs/data_dictionary.md).

Key design rules: items and payments are aggregated to order level before any join (the negative controls in [reports/data_quality_report.md](reports/data_quality_report.md) show what happens otherwise), every null or outlier treatment is logged with its business reason, and no data is dropped without a named rule.

## Business questions

| ID | Area | Question |
|---|---|---|
| A1 | Performance | Revenue, orders and basket size trend |
| A2 | Performance | Month-over-month growth |
| A3 | Performance | Category contribution |
| A4 | Performance | Region contribution |
| A5 | Performance | Seller revenue concentration |
| B1 | Operations | Delivery time and where it is slowest |
| B2 | Operations | On-time vs late share and how late |
| B3 | Operations | Cancellations by seller and state |
| B4 | Operations | Sellers and states with most late deliveries |
| C1 | Customer | Review score and distribution |
| C2 | Customer | Delivery delay vs review score (association only) |
| C3 | Customer | Repeat purchase |
| C4 | Customer | RFM segments |
| C5 | Customer | Satisfaction by region and category |

## KPIs

K1 revenue, K2 orders, K3 AOV, K4 MoM growth, K5 category share, K6 region share, K7 seller concentration, K8 delivery time, K9 on-time rate, K10 late rate, K11 average delay, K12 cancellation rate, K13 average review score, K14 low-score share, K15 repeat purchase rate, K16 RFM segment, K17 regional satisfaction. Full definitions (numerator, denominator, filters, interpretation): [docs/kpi_definitions.md](docs/kpi_definitions.md).

## Findings

Full write-up with sources: [reports/business_insights.md](reports/business_insights.md); one-page version: [reports/executive_summary.md](reports/executive_summary.md).

| KPI | Value |
|---|---|
| K1 Revenue (delivered, item price) | {mm(E['revenue'], sE + ':revenue')} |
| K2 Delivered orders | {n0(E['orders'], sE + ':orders')} |
| K3 AOV | R$ {d2(E['aov'], sE + ':aov')} |
| K9 On-time rate | {pc(E['ontime_rate'], sE + ':ontime_rate')} |
| K13 Average review score | {d2(E['avg_score'], sE + ':avg_score')} |
| K15 Repeat purchase rate | {pc(E['repeat_rate'], sE + ':repeat_rate')} |

- Growth has flattened: Jan-Aug 2018 is {pc(E['yoy_jan_aug_growth'], sE + ':yoy_jan_aug_growth', 0)} above 2017, but median monthly growth in 2018 is {pc(E['mom_2018_median'], sE + ':mom_2018_median')}.
- Late orders average {d2(C2['late_mean_score'], 'eda_c2_delay_vs_score.json:late_mean_score')} stars against {d2(C2['on_time_mean_score'], 'eda_c2_delay_vs_score.json:on_time_mean_score')} on time (Spearman {d3(C2['spearman_days_vs_estimate_rho'], 'eda_c2_delay_vs_score.json:spearman_days_vs_estimate_rho')}, rank-biserial {d3(C2['rank_biserial_effect'], 'eda_c2_delay_vs_score.json:rank_biserial_effect')}); association only.
- Lateness is regional: {S(E['late_state_worst'], sE + ':late_state_worst')} {pc(E['late_state_worst_rate'], sE + ':late_state_worst_rate')} late against {pc(st_late.late_rate['SP'], 'eda_late_by_state.csv')} in SP.
- Three states are {pc(E['top3_state_share'], sE + ':top3_state_share')} of revenue; the top 10 sellers are {pc(E['top10_seller_share'], sE + ':top10_seller_share')}.
- Only {pc(E['repeat_rate'], sE + ':repeat_rate')} of customers buy twice.

## Recommendations

See [reports/recommendations.md](reports/recommendations.md): cut very late deliveries, set per-state delivery estimates, run a measured second-purchase campaign, protect service in the core states, track unavailable plus cancelled together, and fix the lowest-scoring category and states.

## Power BI dashboard

Generated by scripts/make_pbip.py and captured from Power BI Desktop by scripts/pbi_snapshot.py.

![Executive Overview](reports/figures/powerbi_executive.png)
![Operations and Delivery](reports/figures/powerbi_operations.png)
![Customer Experience](reports/figures/powerbi_customer.png)

## Repository layout

| Path | Contents |
|---|---|
| notebooks/ | 01_exploration, 02_cleaning, 03_eda_analysis (run top to bottom) |
| sql/ | schema.sql, load.sh, kpi_queries.sql, business_analysis.sql |
| scripts/ | KPI code, reconciliation, DAX replica, Excel and report builders, checks |
| data/processed/ | The 9-table star schema |
| powerbi/ | OlistAnalytics.pbip (model + report), star-schema CSVs, DAX measures, model doc, build guide, themes, check-page values |
| excel/ | Validation workbook with pivots and a live Pivot_Checks sheet, pivot and Power Query guide |
| reports/ | Data quality report, insights, recommendations, executive summary, result tables, figures |
| docs/ | Scope, KPI definitions, data dictionary, schema diagram, progress log |

## Reproduce

Needs macOS or Linux, [uv](https://github.com/astral-sh/uv), PostgreSQL 16 with a running local server (macOS: brew install postgresql@16 and brew services start postgresql@16), and optionally LibreOffice (to verify the Excel workbook) and mermaid-cli (only to redraw the schema PNG).

~~~bash
git clone <this repository> ecommerce-analytics && cd ecommerce-analytics
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
# download the Kaggle dataset and unzip the 9 CSVs into data/raw/
bash scripts/reproduce.sh
~~~

scripts/reproduce.sh runs, in order: the three notebooks (nbconvert --execute), the pytest suite, sql/load.sh (creates the local database olist and loads the star schema; writes only to that local database), the business SQL, the Power BI export, the reconciliation, the Excel build and verification, the report generator and the number-trace check. It stops at the first failure. Expected end state: reconciliation shows zero differences and every check prints its pass line.

### Excel and Power BI (Windows, needs Microsoft Excel and Power BI Desktop)

~~~powershell
py -m pip install -r requirements.txt pywin32
powershell -ExecutionPolicy Bypass -File scripts
un_bi.ps1 -Desktop
~~~

scripts/run_bi.ps1 rebuilds the workbook, adds the pivots and recalculates it in Microsoft Excel (every status cell must read OK), generates powerbi/OlistAnalytics.pbip, validates it against the Microsoft report schemas and the TMDL parser, runs the tests, then opens it in Power BI Desktop, refreshes the model from powerbi/data/ and runs every check-page row and every visual query as DAX. Results: reports/results/excel_verification.json and powerbi_verification.json.

To use the report: open powerbi/OlistAnalytics.pbip in Power BI Desktop and click Refresh. If the repository is in another folder, set the DataFolder parameter (Transform data > Manage parameters) to the full path of powerbi/data/ with a trailing backslash, or rerun scripts/make_pbip.py. Hide or delete the Check page before publishing.

## Verification

Python, SQL and DAX agree: the reconciliation compares Python with SQL and with a Python replica of the DAX, and the Power BI check page compares every DAX measure, computed by Power BI itself, with the Python value. The Excel workbook recomputes the KPIs with worksheet formulas and pivots and compares them with Python. Not covered: the Power BI Service (publishing, scheduled refresh, sharing), which needs an organisational account.
"""
readme = readme.replace("~~~", "```")
(ROOT / "README.md").write_text(readme)

with open(RES / "number_trace.csv", "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["text", "source"]); w.writerows(TRACE)
print(len(TRACE), "numbers traced")
