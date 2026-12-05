"""Run the synthetic S3-to-Azure demonstration entirely on loopback."""

import base64
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
from contextlib import ExitStack, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

import boto3
import pyarrow as pa
import pyarrow.parquet as pq
from azure.storage.blob import BlobServiceClient
from botocore.config import Config
from moto.server import ThreadedMotoServer
from pyspark.sql import SparkSession

from cloud.upload_raw import upload
from src.etl.monthly_sales import SAMPLE
from src.pipeline import GOLD_MONTHLY, publish


@contextmanager
def blob_service(work):
    entry = (
        Path(__file__).parent / "emulator/node_modules/azurite/dist/src/blob/main.js"
    )
    node = shutil.which("node")
    if not node or not entry.is_file():
        raise RuntimeError("Install Node.js and run npm ci --prefix cloud/emulator")
    key = base64.b64encode(secrets.token_bytes(32)).decode()
    log = work / "azurite-startup.log"
    with log.open("wb") as stream:
        process = subprocess.Popen(
            [
                node,
                str(entry),
                "--location",
                str(work / "azurite"),
                "--silent",
                "--disableTelemetry",
                "--blobHost",
                "127.0.0.1",
                "--blobPort",
                "0",
            ],
            env={**os.environ, "AZURITE_ACCOUNTS": "northstar:" + key},
            stdout=stream,
            stderr=subprocess.STDOUT,
        )
    try:
        deadline = time.monotonic() + 35
        while time.monotonic() < deadline:
            output = log.read_text(encoding="utf-8", errors="replace")
            match = re.search(
                r"successfully listens on (http://127\.0\.0\.1:\d+)", output
            )
            if match:
                with BlobServiceClient(
                    account_url=match[1] + "/northstar",
                    credential=key,
                    api_version="2023-11-03",
                    use_env_settings=False,
                ) as service:
                    yield service
                return
            if process.poll() is not None:
                raise RuntimeError("Azurite exited during startup: " + output[-600:])
            time.sleep(0.15)
        raise TimeoutError("Azurite did not start within 35 seconds")
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def transfer(spark, work, s3, storage):
    source = publish(spark, SAMPLE, work / "source")
    batch = Path(source["directory"])
    owner, bucket = "123456789012", "northstar-sample"
    s3.create_bucket(Bucket=bucket)
    upload(batch, bucket, owner, s3)
    repeated = upload(batch, bucket, owner, s3)
    prefix = f"northstar/raw/{batch.name}/"
    listed = {row["Key"] for row in s3.list_objects_v2(Bucket=bucket)["Contents"]}
    if listed != set(repeated["keys"]):
        raise ValueError("Uploaded keys differ from the batch manifest")

    restored = work / "restored"
    for name, expected in source["input_sha256"].items():
        with s3.get_object(Bucket=bucket, Key=prefix + name)["Body"] as stream:
            payload = stream.read()
        if hashlib.sha256(payload).hexdigest() != expected:
            raise ValueError(f"Raw checksum mismatch: {name}")
        target = restored / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)

    result = publish(spark, restored, work / "processed")
    if result["batch_id"] != source["batch_id"]:
        raise ValueError("Restored inputs produced a different batch identifier")
    container = storage.create_container("curated")
    blob = container.get_blob_client(batch.name + "/" + GOLD_MONTHLY)
    curated = Path(result["directory"]) / GOLD_MONTHLY
    with curated.open("rb") as stream:
        blob.upload_blob(stream, overwrite=False)
    downloaded = blob.download_blob().readall()
    sha = hashlib.sha256(downloaded).hexdigest()
    if sha != result["tables"][GOLD_MONTHLY]["sha256"]:
        raise ValueError("Curated blob differs from the published Parquet")
    rows = pq.read_table(pa.BufferReader(downloaded)).to_pylist()
    amounts = {
        str(row["order_month"]): str(row["net_sales_before_refunds_eur"])
        for row in rows
    }
    if amounts != {"2026-01-01": "50.00", "2026-02-01": "30.00"} or len(rows) != 2:
        raise ValueError(f"Sample monthly sales reconciliation failed: {amounts}")
    return {
        "mode": "local-emulators",
        "s3": "Moto",
        "azure_blob": "Azurite",
        "batch_id": batch.name,
        "verified_raw_objects": len(listed),
        "raw_upload_passes": 2,
        "gold_readback_sha256": sha,
        "net_sales_before_refunds_eur": amounts,
    }


def main():
    os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")
    with TemporaryDirectory(prefix="northstar-demo-") as tmp, ExitStack() as stack:
        work = Path(tmp)
        storage = stack.enter_context(blob_service(work))
        server = ThreadedMotoServer(ip_address="127.0.0.1", port=0, verbose=False)
        server.start()
        stack.callback(server.stop)
        host, port = server.get_host_and_port()
        s3 = boto3.client(
            "s3",
            endpoint_url=f"http://{host}:{port}",
            region_name="us-east-1",
            aws_access_key_id="local-demo",
            aws_secret_access_key="local-demo",
            config=Config(proxies={}, s3={"addressing_style": "path"}),
        )
        stack.callback(s3.close)
        spark = (
            SparkSession.builder.master("local[2]")
            .appName("NorthstarStorageDemo")
            .config("spark.sql.shuffle.partitions", "2")
            .getOrCreate()
        )
        stack.callback(spark.stop)
        receipt = transfer(spark, work, s3, storage)
    json.dump(receipt, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main()
