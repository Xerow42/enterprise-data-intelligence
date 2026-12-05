# Northstar Retail · Portfolio case study

A store manager asks two different questions: how much merchandise sold after line discounts, and who checks stock before requesting a transfer? The first answer comes from transaction records. The second comes from a written operating procedure. The demo keeps the financial calculation in Spark and links document answers to a verifiable passage.

![Local sales dashboard showing the complete synthetic batch](demo/dashboard.png)

[Watch the short local walkthrough](demo/retail-walkthrough.mp4)

```mermaid
flowchart TD
    I["Approved files"] --> B["Bronze snapshot"]
    B --> S["Spark validation"]
    S --> Q["Rejected records"]
    S --> G["Silver facts and Gold totals"]
    G --> P["Power BI project"]
    G --> A["Read-only API"]
    B --> R["Report search and local model"]
    R --> A
    A --> U["React dashboard"]
```

## A transaction you can check by hand

ORD-001 contains two lamps at €20, a €5 whole-line discount, and a €15 notebook. Its contribution to January is €50. February adds €30. The local dashboard reads both results from published Parquet. The latest timestamp identifies the publication, and each source link includes the batch identifier so a later publication cannot silently change an older citation.

## What the tests exposed

An early local model quoted Lille's procedure in response to questions about another city. Exact citation matching guaranteed that a sentence existed; it did not guarantee that it answered the question. Scope checks now cover location, time, quantities and personal identification. The first separate evaluation scored 19/20. The regression results and benchmark limitations are documented in [the evaluation notes](document_evaluation.md).

## Release boundaries

The current evidence covers local data processing, browser interactions, real local model inference, and structural checks of the Power BI project. The next acceptance evidence is a Power BI Desktop refresh, screenshots and PBIX export, followed by a genuine S3 upload and Azure job with a redacted execution record and resource cleanup.

**Portfolio description:** Built a reproducible PySpark retail pipeline with validated Parquet outputs, a FastAPI and React analytics dashboard, and a local document assistant with source citations. Tested both numeric results and when the assistant should abstain.

## No-account demonstration

With Python 3.12, Java 17 and Node 22+ installed on Windows, double-click `Lancer-Northstar.cmd`. It prepares project dependencies, publishes the sample, starts FastAPI on a free local port and opens the browser. The first run needs internet access to install packages. Close the terminal to stop the demo.

The [storage integration receipt](evidence/storage-local.json) comes from sending ten files through a local S3 server, reprocessing their downloaded bytes with Spark and reading the resulting Parquet back through the local Azure Blob API. January and February reconcile to €50 and €30. See the [storage demonstration guide](../cloud/README.md#complete-local-demonstration).
