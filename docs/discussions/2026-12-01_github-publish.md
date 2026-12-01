# 2026-12-01: Publish the project to GitHub

## Question
Push the finished project to GitHub.

## Options considered
- Private repository (can be made public later).
- Public repository (portfolio visibility).

## Decision
Public repository `Hemlata009/olist-ecommerce-analytics`, branch `main`, owner's choice.

## Reason
Portfolio project. Notes accepted by the owner: the processed Olist CSVs are included (dataset licence CC BY-NC-SA 4.0, attribution in README), and the Power BI `DataFolder` parameter holds the local path of `powerbi/data/`.

## Next steps
- Owner checks the repository page and README on GitHub.

## Follow-up: dashboard screenshots (2026-12-01)
- `scripts/pbi_snapshot.py` opens each page in Power BI Desktop, refreshes, captures the window (DPI-aware) and `scripts/crop_report_page.py` crops it to the report page. Images: `reports/figures/powerbi_executive.png`, `powerbi_operations.png`, `powerbi_customer.png`, shown in the README and on the portfolio case study.
- Polish found from the images: slicers changed to dropdowns, legend labels without KPI codes, clipped Top 10 sellers card fixed, single-bar order status chart dropped so the seller scorecard has room. DAX checks re-run: 51 of 51 OK, all visual queries OK.
