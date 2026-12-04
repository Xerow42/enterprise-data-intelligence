# Enterprise Data Intelligence Platform

Northstar Retail is a fictional retailer. This repository builds monthly sales figures from order lines and provides an offline lookup for approved operations reports. All demonstration data is synthetic.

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

The Lille example quotes a passage and names its document and section. Paris has no approved evidence and returns `insufficient_evidence` with an empty citation list. Pass `--reports path/to/batch/bronze/reports` to query a specific published snapshot. The pilot covers four passages and five reviewed question formulations. Free-form retrieval and model-generated answers are future work.

## Verification

```shell
python -m unittest discover -s tests -v
python -m scripts.benchmark_sales
```

The original integration test checks the January and February reference amounts. The additional tests cover malformed records, Parquet types, separate calendar years, safe replay, concurrent publication, and evidence-based abstention. GitHub Actions runs the suite on Linux and Windows for pull requests targeting `main` and pushes to `main`.

The optional benchmark generates 100,000 order lines in a temporary directory, checks published amounts against an independent calculation, and prints elapsed publication time, OS and Spark version. See the [architecture and milestone scope](docs/local_platform.md).
