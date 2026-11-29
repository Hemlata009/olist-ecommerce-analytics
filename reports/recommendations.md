# Recommendations

Ordered by expected impact. Each links to a finding in business_insights.md and names the metric that tells you whether it worked. Recommendations are hypotheses from associations in the data; run them as tests where possible.

| # | Recommendation | Finding | Expected effect | Owner (suggested) | Metric | Starting point |
|---|---|---|---|---|---|---|
| 1 | Cut very late deliveries: alert customers and sellers when an order will miss the estimate, and escalate orders late by more than a week | 2 | Fewer 1-2 star reviews | Logistics | K10, K11, K13 (late) | K10 6.8%, K11 10.6 days |
| 2 | Set delivery estimates per state from the delivery-time distribution, not an average, starting with the worst late-rate states | 3 | Fewer broken promises without padding the best states | Logistics, product | K10 by state; promised vs actual days | Worst state AL at 21.4% |
| 3 | Second-purchase campaign for At-Risk High-Value and Recent High-Value customers, with a holdout group | 5 | Higher repeat rate | Marketing, CRM | K15, segment sizes | K15 3.0% |
| 4 | Protect service levels in SP, RJ and MG before pushing growth elsewhere; plan other states as a logistics project | 3, 4 | Reduce revenue risk from one region | Operations | K6 top-3 share, K10 by state | Top 3 states 63.4% of revenue |
| 5 | Treat unavailable plus cancelled as one stock-failure metric; review the highest-cancelling sellers | 6 | Fewer lost orders | Seller management | K12 plus unavailable count | K12 0.63%; unavailable 609 |
| 6 | Review office_furniture listings and the lowest-scoring states with enough reviews | 7 | Higher K13 where it is lowest | Category management | K17 by state, K13 by category | office_furniture at 3.62 |
| 7 | Plan 2018 targets on the current run rate, not the 2017 ramp | 1 | Realistic goals | Finance, strategy | K4, K2 | 2018 median MoM 0.9% |
| 8 | Keep K1 on item price everywhere; reconcile against finance if payment totals are reported | 8 | No double counting | Analytics | Data checks, reconciliation table | 0 differences today |

## What this analysis cannot tell you

- Causes: late delivery and low scores move together, but sellers, categories and regions overlap with both.
- Marketing and pricing effects: the dataset has no campaign, price-history or traffic data.
- Anything after 2018-10: the extract ends there, and months outside the K4 window are partial.
