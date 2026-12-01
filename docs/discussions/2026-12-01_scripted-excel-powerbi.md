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

## Next steps
- Power BI PBIP build and DAX check against `powerbi/check_page_expected_values.csv`.
- `decigraph confirm` stays with the owner.
