# 2026-12-01: Finish the Excel and Power BI owner steps with scripts

## Question
The build was complete except the owner-only steps: Excel pivots, the Power BI report (3 pages plus a check page), and `decigraph confirm`. Can these be finished without UI clicks, and then improved in a loop until the project is production grade?

## Options considered
1. Computer use (click through Excel and Power BI Desktop). Not available in this session.
2. Script the real apps: Excel through COM (pywin32), Power BI as a PBIP project (TMDL model + PBIR report) opened in Power BI Desktop, with the measures checked by DAX queries against the running model.
3. Leave the steps to the owner.

## Decision
Option 2. Work in parts: Excel first, then Power BI, then improvement iterations. Each part is tested before the next.

## Reason
COM drives Microsoft Excel itself, so the workbook formulas are now verified by Excel rather than only LibreOffice, and the pivots are reproducible. PBIP is text, so the model and report can be versioned and diffed; Power BI Desktop is installed on this machine to open and check it.

## Outcome so far
- Excel: `scripts/excel_pivots.py` adds P1 to P6 and a live `Pivot_Checks` sheet (GETPIVOTDATA vs KPI sheet and saved results). Full recalculation in Excel 16: 211 status cells, 0 not OK (`reports/results/excel_verification.json`).
- Workbook grew from 10.5 MB to about 22 MB because the three pivot caches are saved with data (kept so pivots work without a refresh).

- Power BI: `scripts/make_pbip.py` generates `powerbi/OlistAnalytics.pbip` (TMDL model: 13 tables, 54 measures, 12 relationships; PBIR report: 4 pages, 50 visuals). `scripts/validate_pbip.py` checks every report JSON file against Microsoft's published schemas and parses the model with Microsoft's TmdlSerializer. `scripts/pbi_verify.py` refreshes the model inside Power BI Desktop and runs DAX through ADOMD.NET: 46 of 46 check-page rows OK, row counts match, every visual query runs.
- Bug found by the real DAX engine: `VAR id` in `dim_seller[Revenue Rank]` (from `dax_measures.dax`) does not parse because `id` is reserved in DAX. The Python replica could not catch this. Renamed to `sid`.
- Report design choices: every visual uses an explicit measure (implicit measures are discouraged in the model); Top 10 / Bottom 10 / 50+ order filters are measures, not visual filters, so they are visible in DAX and testable; the check page computes every expected value with one generated `[Check Actual]` SWITCH measure.

## Improvement rounds (senior analyst review)
1. Round 1: report opened in Desktop with data; found clipped KPI cards, cluttered auto subtitles, duplicate slicer headers. Fixed.
2. Round 2: trend lines plunged on thin 2016 months, so trend visuals use complete months only (same rule as K4); donut replaced by a bar chart; on-time vs late uses the reserved good/bad colours; report-only helper measures (latest MoM, Top 10 category, lowest-scoring category, sellers 50+, trend) added to the check page with expected values from the saved analysis results. 51/51 OK.
3. Round 3: production readiness: static tests for the PBIP (every visual field exists in the model, no overlaps, every KPI on the check page, no reserved DAX names), generator runs off Windows using the committed base theme, one-command `scripts/run_bi.ps1`, docs and README updated.

## Next steps
- `decigraph confirm` stays with the owner.
- Optional: publish to the Power BI Service (needs an organisational account).
