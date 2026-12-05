# Sales, returns and stock reporting

Open `powerbi/Northstar.pbip` in Power BI Desktop with support for enhanced report format and refresh the model. The editable project embeds only synthetic data from the identified batch. It requires neither a gateway nor an external data source. To refresh from *another* publication, regenerate the project into a new folder using `python -m scripts.build_powerbi BATCH DESTINATION`. The portable demo targets small batches (10,000 combined model rows). There is no automatic synchronization with the local dashboard.

| Page | Use |
| --- | --- |
| Executive Overview | Net and gross sales, discounts, orders, units and average basket |
| Regional and Product Performance | Slice the same facts using store region, product category and date |
| Inventory and Returns | Compare returns by return date and stockouts by inventory observation date |
| Data Quality and Freshness | Read the immutable batch ID, UTC ingestion time and count of rejected records |

Sales grain is one accepted order line. Return grain is one return event against a specific sale line. Inventory grain is one observed date/store/product. Product, Store and Calendar each filter the three facts. The publication table is disconnected so business filters do not change batch-level quality counts. The Power BI exporter rejects duplicate dimension keys, unknown fact keys, negative inventory, returns before sale and cumulative returns above units sold.

| Check on the synthetic sample | Expected |
| --- | ---: |
| Gross sales / discounts / net before refunds | €85 / €5 / €80 |
| Distinct orders / units / average basket | 2 / 6 / €40 |
| Returned units / sold units, across the selected event dates | 1 / 6 (16.7%) |
| Zero-stock observations / recorded observations | 1 / 3 (33.3%) |

The period return rate divides units returned during the period by units sold during that period. It can exceed 100% and is blank when there are no sales. Sales amounts are before refunds. The stockout rate describes observed product-store-days; missing observations are unknown.

The portable report files were checked against Microsoft's report JSON schemas. Visual rendering, slicer behavior and export to PBIX require validation in Power BI Desktop. The same totals can already be explored in the browser dashboard.

The sample refresh workflow runs on demand. To opt in to a Monday 06:17 UTC check on GitHub-hosted compute, set the repository variable NORTHSTAR_SCHEDULE_ENABLED to true. Each run uses an ephemeral warehouse, publishes twice, checks that the second run reused the batch, and records row counts and the batch ID in the Actions summary.

## Optional demand forecast

Run `python -m scripts.forecast_demand data/forecast_demo/daily_units.csv`. The separate teaching series contains 70 consecutive synthetic observations generated from a weekday pattern, gradual trend and bounded noise. The first 56 days fit a linear model predicting daily units from the observation seven days earlier. Each of the last 14 days is a one-day-ahead prediction using only an observation already known at its forecast origin. The weekly seasonal baseline predicts the previous week's units. Mean absolute error was 2.68 units for the fitted model and 3.21 for the baseline. The short January/February transactions in the operational sample are insufficient to evaluate real demand.

## Verify this report in Power BI Desktop

Open the extracted `powerbi/Northstar.pbip` with its sibling Report and SemanticModel folders. Select **Home → Refresh** to load the embedded synthetic data. The steps below verify the report against independently calculated values.

| Page and selection | Expected result |
| --- | --- |
| Executive Overview, all filters cleared | €85 gross, €5 discounts, €80 net, two orders, six units, €40 average basket |
| Regional and Product Performance, Hauts-de-France and Home, 31 Jan 2026 | €35 net, two units |
| Regional and Product Performance, Auvergne-Rhône-Alpes and Stationery, 1 Feb 2026 | €30 net, three units |
| Inventory and Returns, all dates, all regions and categories | At the date level, 31 Jan has one zero-stock observation out of two. On 2 Feb the single return has no same-day sales denominator. Across the full period the underlying rates are 1/3 stockouts and 1/6 returns. |
| Data Quality and Freshness | Zero rejected rows and the UTC publication timestamp for the embedded batch |

Save a screenshot of each page and use **File → Save As** with the Power BI report (.pbix) format. Opening the project, refreshing the model and observing these results in Desktop closes the native report acceptance step.
