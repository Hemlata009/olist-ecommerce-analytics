# E-Commerce Marketplace Operations & Customer Experience Analytics

An end-to-end analytics project on the Olist Brazilian e-commerce dataset: cleaning to a star schema, a PostgreSQL layer, Python analysis, Excel validation, and Power BI assets, with one KPI definition reconciled across Python, SQL and DAX.

## Overview

| | |
|---|---|
| Data | Olist public dataset, orders from 2016-09 to 2018-10, nine CSV files, 99,441 orders |
| Tools | Python (pandas, SciPy, matplotlib), PostgreSQL 16, Excel (xlsxwriter, XLOOKUP), Power BI (DAX) |
| Scope | Frozen in [docs/scope_v1.md](docs/scope_v1.md); every decision is in the Decision Graph (.decisions/) |
| Verification | 82 KPI columns compared across Python, SQL and a DAX replica, 0 differences ([reports/results/reconciliation.csv](reports/results/reconciliation.csv)) |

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

```mermaid
flowchart LR
    RAW[data/raw 9 CSVs] --> N1[01_exploration]
    RAW --> N2[02_cleaning]
    N2 --> STAR[data/processed star schema]
    STAR --> PG[(PostgreSQL olist)]
    PG --> SQL[sql/kpi_queries.sql and business_analysis.sql]
    STAR --> PY[scripts/kpis.py]
    STAR --> PBI[powerbi/data CSVs]
    PBI --> DAX[DAX measures and Python replica]
    SQL --> REC{reconcile.py}
    PY --> REC
    DAX --> REC
    STAR --> XL[Excel workbook]
    PY --> N3[03_eda_analysis]
    REC --> REP[reports and README]
    N3 --> REP
```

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
| K1 Revenue (delivered, item price) | R$ 13.22 M |
| K2 Delivered orders | 96,478 |
| K3 AOV | R$ 137.04 |
| K9 On-time rate | 93.2% |
| K13 Average review score | 4.09 |
| K15 Repeat purchase rate | 3.0% |

- Growth has flattened: Jan-Aug 2018 is 141% above 2017, but median monthly growth in 2018 is 0.9%.
- Late orders average 2.27 stars against 4.29 on time (Spearman -0.176, rank-biserial -0.638); association only.
- Lateness is regional: AL 21.4% late against 4.5% in SP.
- Three states are 63.4% of revenue; the top 10 sellers are 13.3%.
- Only 3.0% of customers buy twice.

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

```bash
git clone <this repository> ecommerce-analytics && cd ecommerce-analytics
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
# download the Kaggle dataset and unzip the 9 CSVs into data/raw/
bash scripts/reproduce.sh
```

scripts/reproduce.sh runs, in order: the three notebooks (nbconvert --execute), the pytest suite, sql/load.sh (creates the local database olist and loads the star schema; writes only to that local database), the business SQL, the Power BI export, the reconciliation, the Excel build and verification, the report generator and the number-trace check. It stops at the first failure. Expected end state: reconciliation shows zero differences and every check prints its pass line.

### Excel and Power BI (Windows, needs Microsoft Excel and Power BI Desktop)

```powershell
py -m pip install -r requirements.txt pywin32
powershell -ExecutionPolicy Bypass -File scripts
un_bi.ps1 -Desktop
```

scripts/run_bi.ps1 rebuilds the workbook, adds the pivots and recalculates it in Microsoft Excel (every status cell must read OK), generates powerbi/OlistAnalytics.pbip, validates it against the Microsoft report schemas and the TMDL parser, runs the tests, then opens it in Power BI Desktop, refreshes the model from powerbi/data/ and runs every check-page row and every visual query as DAX. Results: reports/results/excel_verification.json and powerbi_verification.json.

To use the report: open powerbi/OlistAnalytics.pbip in Power BI Desktop and click Refresh. If the repository is in another folder, set the DataFolder parameter (Transform data > Manage parameters) to the full path of powerbi/data/ with a trailing backslash, or rerun scripts/make_pbip.py. Hide or delete the Check page before publishing.

## Verification

Python, SQL and DAX agree: the reconciliation compares Python with SQL and with a Python replica of the DAX, and the Power BI check page compares every DAX measure, computed by Power BI itself, with the Python value. The Excel workbook recomputes the KPIs with worksheet formulas and pivots and compares them with Python. Not covered: the Power BI Service (publishing, scheduled refresh, sharing), which needs an organisational account.
