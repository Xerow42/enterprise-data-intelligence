# Cloud demonstration

The local project runs independently. The following operations target existing private resources and may incur storage, request or compute charges. There is no cloud credential in this repository.

1. Publish the synthetic local sample and note its batch directory. Preview the S3 keys with `python -m cloud.upload_raw BATCH --bucket BUCKET --owner ACCOUNT`. Preview verifies every Bronze hash locally. To upload, install boto3 (1.37 or later), authenticate with a short-lived role scoped to this prefix, then add `--apply`. The command sends bytes under the immutable batch ID with server-side encryption, ownership checks and SHA-256 checksums. A retry verifies objects already created. Capture the batch ID, object count and checksums in a redacted execution record.
2. Transfer the two sales CSVs for that same S3 prefix into a private Azure Databricks Unity Catalog volume backed by Azure storage, preserving file names. Verify their SHA-256 values against the batch. Use approved short-lived credentials for each side.
3. On a job cluster with Spark 4 and UTC session timezone, make the repo root importable. Run `python -m cloud.azure_sales /Volumes/CATALOG/SCHEMA/RAW/BATCH /Volumes/CATALOG/SCHEMA/CURATED/BATCH` in the Spark environment. Alternatively call the module's run function with the active notebook Spark session. The job validates both sources, fails on rejected rows and writes monthly Parquet to an unused directory. Keep the run status, UTC time, batch ID and two Gold rows as evidence. After a failed distributed write inspect the target and retry using a fresh unused directory.
4. Configure compute termination and a cost alert before the demonstration. Stop compute after the run and apply your retention policy to the private objects. A genuine S3 receipt and Azure job result are required to validate F09.

## Complete local demonstration

Moto implements the S3 API locally. Azurite implements Azure Blob Storage locally. The demonstration launches both on private loopback ports, issues temporary demo credentials, and closes them at the end. It runs from the repository root using Python 3.12, Java 17 and Node 22+. The first installation downloads open-source dependencies.

```powershell
.\.venv\Scripts\python.exe -m pip install -r cloud/requirements-local.txt
npm ci --prefix cloud/emulator
.\.venv\Scripts\python.exe -m cloud.local_demo
```

On Linux use `.venv/bin/python` for the two Python commands. The demo publishes the synthetic fixture, uploads its ten raw inputs twice, downloads and verifies every object, runs PySpark against those downloaded bytes, publishes the resulting Gold Parquet to Blob, downloads it again, verifies its SHA-256 and checks both monthly amounts. A failure exits with an error. Emulator files are temporary. The returned [sample receipt](../docs/evidence/storage-local.json) is an end-to-end local result. Azure Databricks execution and authenticated provider receipts remain separate acceptance evidence.
