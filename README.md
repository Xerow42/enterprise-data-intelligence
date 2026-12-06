# Enterprise Data Intelligence Platform

Northstar Retail is a fictional retailer. This repository builds monthly sales figures from order lines and provides an offline lookup for approved operations reports. All demonstration data is synthetic.

[Guide technique en français : exécution Windows et reconstruction autonome](docs/guide_technique_fr.md)

## Open the project on Windows

Extract the repository archive to your Desktop. With Python 3.12, Java 17 on PATH and Node 22+ installed, double-click **Lancer-Northstar.cmd**. It prepares the local environment, builds the dashboard, publishes the sample and opens the browser. The first run downloads dependencies. The terminal shows the address and stops the service when closed. You can also [watch the recorded walkthrough](docs/demo/retail-walkthrough.mp4).

For Power BI, open `powerbi/Northstar.pbip` from the extracted folder. Keep its two neighbouring folders with it. For the full storage demonstration using local S3 and Azure Blob emulators, see the [zero-account instructions](cloud/README.md#complete-local-demonstration).

## Run the sample

Use Python 3.12, Java 17 (a JDK with `JAVA_HOME` set), and run from the repository root. In PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m src.pipeline
```

On Linux or macOS:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m src.pipeline
```

The command imports both CSVs, the two operations reports and their question catalog. It prints the batch directory, the input and output row counts, reject reasons and checksums. With an activated environment, another local source folder can be processed with `python -m src.pipeline --input path/to/input --output path/to/warehouse`. Use the same layout as `data/sample/`.

| Order month | Gross EUR | Line discounts EUR | Net before refunds EUR | Orders with sales | Units |
| --- | ---: | ---: | ---: | ---: | ---: |
| January 2026 | 55.00 | 5.00 | 50.00 | 1 | 3 |
| February 2026 | 30.00 | 0.00 | 30.00 | 1 | 3 |

Each batch under `warehouse/batches/<batch_id>/` contains:

| Location | Contents |
| --- | --- |
| `bronze/` | Byte-for-byte input copies, including reports and approved question catalog |
| `silver/orders.parquet` | Unique valid orders with typed calendar dates |
| `silver/sales_lines.parquet` | Valid lines connected to their orders, with gross and net euro amounts |
| `gold/monthly_sales.parquet` | One row per calendar month with valid sales |
| `quality/*_rejected.parquet` | Rejected records, source values and a primary reason |
| `manifest.json` | UTC ingestion time, source hashes, rule version, table hashes, counts and reasons |

A repeat with identical inputs returns the existing batch with `"reused": true`. A changed input creates a separate batch. The original command `python src/etl/monthly_sales.py` still displays the sample in the terminal. The [data dictionary](docs/data_dictionary.md) defines the metric and the accepted inputs.

## Ask a document question

Examples from an activated environment:

```shell
python -m src.report_qa "Qui vérifie la réserve à Lille ?"
python -m src.report_qa "Qui vérifie la réserve à Paris ?"
```

The Lille example quotes a passage and names its document and section. Paris has no approved evidence and returns `insufficient_evidence` with an empty citation list. Pass `--reports path/to/batch/bronze/reports` to query a specific published snapshot. The CLI uses four source passages. See the local dashboard section for search and optional model support.

## Verification

```shell
python -m unittest discover -s tests -v
python -m scripts.benchmark_sales
```

The original integration test checks the January and February reference amounts. The additional tests cover malformed records, Parquet types, separate calendar years, safe replay, concurrent publication, and evidence-based abstention. GitHub Actions runs the suite on Linux and Windows for pull requests targeting `main` and pushes to `main`.

The optional benchmark generates 100,000 order lines in a temporary directory, checks published amounts against an independent calculation, and prints elapsed publication time, OS and Spark version. See the [architecture and milestone scope](docs/local_platform.md).

## Local dashboard and API

With the virtual environment active, publish the sample, build the React client, then start the read-only service from the repository root. Node 22+ and npm are required to build the client.

```shell
python -m src.pipeline
npm ci --prefix frontend
npm run build --prefix frontend
python -m uvicorn src.api:app --host 127.0.0.1
```

Open http://127.0.0.1:8000/ for the monthly dashboard or /docs for the interactive API. Six indicators update when a month is selected. Average basket divides net merchandise sales before refunds by orders with valid sales. The publication time refers to the displayed batch. The API opens the most recently published complete snapshot, or returns HTTP 503 when none exists. Set NORTHSTAR_WAREHOUSE to select another warehouse directory before startup.

| Endpoint | Output |
| --- | --- |
| GET /health | Latest publication time, batch ID and pipeline version |
| GET /kpis (optional month=YYYY-MM) | Sorted month rows with decimal euro strings |
| GET /reports/search?q=réserve | Ranked matching sections with links to the original report snapshot |
| POST /chat | Send a JSON object with a question field; receive a quotation and citations or an abstention |

The sample catalog covers 13 approved formulations. Search ranks report sections by distinct shared keywords. The default assistant uses reviewed answers. An optional local Ollama server with an installed chat model handles every question through keyword retrieval and quotation selection when configured: set NORTHSTAR_OLLAMA_MODEL to that model's exact name before starting the API. It sees at most four retrieved passages. The API accepts a quotation only if it appears verbatim in the selected passage. A quotation can still be irrelevant; check its context. An unavailable model returns `model_unavailable`. An unsupported or invalid quotation returns `insufficient_evidence`. A live local evaluation with Qwen2.5 1.5B is recorded in [the evaluation notes](docs/document_evaluation.md). All model traffic stays on loopback.

## Power BI and cloud demonstration

Open the [editable Power BI project](powerbi/Northstar.pbip) in Power BI Desktop. Four pages cover sales, regional and product performance, inventory and returns, and publication quality. The [reporting guide](docs/retail_reporting.md) explains the star schema, measures, sample checks and refresh steps. The [cloud guide](cloud/README.md) documents the S3 raw upload and Azure Spark job, including the distinction between local checks and live provider evidence.

The model-enabled path scored 18/20 on development questions and 20/20 on the separate regression questions. See the [test method and failure analysis](docs/document_evaluation.md). A [weekly refresh workflow](.github/workflows/sample-refresh.yml) is opt-in. The reporting guide also includes a date-held-out synthetic demand forecasting exercise.

[Portfolio case study and screen recording](docs/case_study.md)

[Release status against the original ten requirements](docs/release_status.md)

To check the complete local release on Windows, double-click **Verifier-Northstar.cmd**. It runs the tests, starts and checks a temporary dashboard, installs project-local storage emulators, verifies the blob round trip, benchmarks 100,000 input lines and evaluates the small forecast. It also evaluates both question sets when Ollama is running with the installed local model. It reports a skipped model explicitly. Keep the terminal open until the final status. Power BI rendering is checked separately in Desktop.
