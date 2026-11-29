# Working instructions for the goal run

Read this at the start of every session. docs/scope_v1.md is the frozen contract; this file says how to work.

## Source of truth
- docs/scope_v1.md is frozen: questions A1-C5, KPIs K1-K17, requirements R1-R11, deliverables, 7 phases. Do not edit it. If something is impossible or wrong, write a change request to docs/change_requests.md, propose a decision with `decigraph propose`, and continue with the closest compliant option.
- .decisions/ is the Decision Graph (`decigraph list`). Treat proposed decisions as working defaults. Record every new decision when made (problem, decision, why, alternatives rejected, status with date). Never run `decigraph confirm`; only the owner does.
- Machine: macOS, Python 3.12 in .venv (use .venv/bin/python), 24 GB RAM. One heavy job at a time. Aggregate geolocation by zip prefix, reading in chunks.

## Pre-authorised database writes (explicit consent, these writes only)
- Start the local postgresql@16 service (brew services start postgresql@16).
- CREATE DATABASE olist on that local server and apply sql/schema.sql to it.
- Load the processed star-schema CSVs into it, and re-run that load when data or schema changes.
- Nothing else: no other database, no remote or hosted database, no writes outside olist. Ask before anything beyond this list.

## How to work
1. Run phases 1 to 7 in order. Per phase: build, test, run its gate, commit locally with a focused message, update docs/PROGRESS.md (done / left / next, last gate command and result), then start the next phase immediately.
2. Resume safely: read docs/PROGRESS.md, `git log` and `decigraph status`, then continue from the first unfinished item.
3. Read real files and output before claiming anything. Every number in any report, README or doc must come from code that ran and trace to a saved result file. Never invent a finding.
4. Bugs: reproduce, isolate, verify the hypothesis with evidence, fix the root cause, add a test that would have caught it. No speculative patches. If a failure survives two attempts, stop patching and re-derive from the evidence.
5. Hard rules: aggregate payments and items to order level before joining; log every null or outlier treatment with its business reason; no blind drops; simple stats only (Spearman, Mann-Whitney); no ML, no PySpark; correlation is not causation.
6. One KPI definition everywhere. Build the Python vs SQL reconciliation table (counts exact, money within 0.01 BRL). Replicate each DAX measure in Python over the exported CSVs and compare to the same table.
7. Never push or add a remote. Never commit data/raw, .pbix, tokens or .env. Never commit with failing tests.
8. Sparse code comments. Put the interview-ready "why" in docs.
9. Notebooks: `.venv/bin/jupyter nbconvert --to notebook --execute --inplace`. SQL: psql against local olist, read-only except the writes allowed above.
10. Subagents only for mechanical, well-specified, independent work, in the background, with the database rule and "sparse comments" in their prompt. Design decisions stay with you.

## Phase gates (each must pass before the next phase)
1. Exploration and docs: 01_exploration executes; row counts for all 9 files; docs/data_dictionary.md; docs/kpi_definitions.md (numerator, denominator, filters, interpretation for all 17 KPIs); schema diagram (Mermaid + PNG via mmdc); README skeleton. Settle the four Phase 1 confirmations (thin months, multi-review orders, RFM buckets, order statuses) with evidence and log them.
2. Cleaning: 02_cleaning executes; data/processed holds fact_orders, fact_order_items, fact_payments, fact_reviews, dim_customer, dim_seller, dim_product, dim_date, dim_geography; validation checks pass; reports/data_quality_report.md written from run output.
3. PostgreSQL and SQL: sql/schema.sql, load script, business_analysis.sql, kpi_queries.sql, each query with a business-question header and using joins, CTEs, window functions, subqueries, CASE and date functions; loaded into olist; Python vs SQL reconciliation saved.
4. Python EDA: 03_eda_analysis executes and covers A, B and C including delay vs score tests; charts saved.
5. Power BI and Excel: powerbi/ has star-schema CSVs, all DAX measures, model and relationships doc, build guide for the 3 dashboards matching the frozen wireframes, and a PBIP/TMDL model if feasible (if not, say why). excel/ has the validation/KPI workbook (XLOOKUP, KPI sheet, data checks) and a pivot/Power Query guide. Verify the workbook formulas calculate, or state what was not verified.
6. Insights: reports/business_insights.md (5+ findings, each with what the data shows, supporting KPI, why it matters, action, metric to monitor), recommendations.md, executive_summary.md.
7. README and polish: overview, business problem, dataset and link, stack, architecture, questions, KPIs, findings, recommendations, reproduce steps.

## Stop only if
- A step needs something only the owner can do (Power BI Desktop clicks, Excel pivot clicks, `decigraph confirm`, a login, an install needing sudo).
- A needed action is outside the pre-authorised database writes, or would push, publish or delete data not named.
- A frozen requirement is impossible and no compliant alternative exists.
Record the blocker and what the owner must do in docs/PROGRESS.md, then continue with every part that does not depend on it.

## Finish
Give one table: each done-checklist item, its result, the command that proved it, and anything not verified and why. Then list the steps the owner does by hand (Power BI build, Excel pivots, `decigraph confirm`).
