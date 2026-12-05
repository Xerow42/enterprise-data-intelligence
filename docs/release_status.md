# Portfolio release status

The no-account edition runs on local Windows or Linux with synthetic inputs. The original blueprint has ten mandatory requirements. The acceptance count gives each requirement equal weight.

| ID | Deliverable | Evidence |
| --- | --- | --- |
| F01 | Import approved sources | Immutable Bronze input copies and checksums |
| F02 | Publish trusted aggregates | Silver and Gold Parquet with exact decimal euros |
| F03 | Trace quality failures | Rejects with reasons and reconciled row counts |
| F04 | Four-page Power BI report | Editable PBIP, ten DAX measures, slicers and schema checks. Desktop rendering, screenshots and PBIX export await an interactive Windows session. |
| F05 | Answer document questions with citations | Local model evaluation and batch-specific report links |
| F06 | Abstain on insufficient evidence | Unsupported locations, dates and identifying information are covered in tests and evaluation fixtures |
| F07 | Read-only API | Health, monthly sales, report search and cited answers |
| F08 | Integrated local UI | Dashboard, publication timestamp, question panel and recorded browser walkthrough |
| F09 | Demonstrate AWS and Azure | The no-account edition verifies S3-compatible ingestion and Azure Blob readback through loopback emulators. Live provider execution remains outside this edition. |
| F10 | Test through GitHub Actions | Python tests and frontend build on Ubuntu and Windows |

Eight of ten original requirements have acceptance evidence. The owner chose zero cloud spending and has no provider accounts. The [local storage receipt](evidence/storage-local.json) documents the substitute demonstration. The [Power BI guide](retail_reporting.md#verify-this-report-in-power-bi-desktop) gives the exact pending native checks.

The optional extension includes an opt-in refresh workflow and a demand-forecast comparison on held-out synthetic dates. They do not affect the mandatory count.
