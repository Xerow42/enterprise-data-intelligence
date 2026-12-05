# Portfolio release status

The no-account edition runs on local Windows or Linux with synthetic inputs. The original blueprint has ten mandatory requirements. The acceptance count gives each requirement equal weight.

| ID | Deliverable | Evidence |
| --- | --- | --- |
| F01 | Import approved sources | Immutable Bronze input copies and checksums |
| F02 | Publish trusted aggregates | Silver and Gold Parquet with exact decimal euros |
| F03 | Trace quality failures | Rejects with reasons and reconciled row counts |
| F04 | Four-page Power BI report | Editable PBIP, ten DAX measures, slicers and schema checks. All four pages were checked in Power BI Desktop on Windows on 5 December 2026. The delivered format is PBIP. |
| F05 | Answer document questions with citations | Local model evaluation and batch-specific report links |
| F06 | Abstain on insufficient evidence | Unsupported locations, dates and identifying information are covered in tests and evaluation fixtures |
| F07 | Read-only API | Health, monthly sales, report search and cited answers |
| F08 | Integrated local UI | Dashboard, publication timestamp, question panel and recorded browser walkthrough |
| F09 | Demonstrate AWS and Azure | The no-account edition verifies S3-compatible ingestion and Azure Blob readback through loopback emulators. Live provider execution remains outside this edition. |
| F10 | Test through GitHub Actions | Python tests and frontend build on Ubuntu and Windows |

Nine of ten original requirements have acceptance evidence. The owner chose zero cloud spending and has no provider accounts. The [local storage receipt](evidence/storage-local.json) documents the substitute demonstration. The [Power BI guide](retail_reporting.md#verify-this-report-in-power-bi-desktop) lists the steps for repeating the checks.

Desktop observations matched the sample data: €80 net across six units, €30 net on 1 February, and regional/category amounts of €35, €15 and €30. Inventory and Returns showed one returned unit, a 16.7% return rate and a 33.3% stockout rate. Data Quality and Freshness displayed the batch identifier, a publication time of 2026-12-04 22:51:33 UTC and zero rejected rows.

The optional extension includes an opt-in refresh workflow and a demand-forecast comparison on held-out synthetic dates. They do not affect the mandatory count.
