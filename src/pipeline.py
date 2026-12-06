"""Publish a complete local batch of retail data."""

import argparse
import csv
import errno
import os
import hashlib
import json
import shutil
from collections import Counter
from datetime import datetime, timezone
from itertools import batched
from pathlib import Path
from tempfile import TemporaryDirectory

import pyarrow as pa
import pyarrow.parquet as pq
from pyspark.sql import SparkSession, functions as F
from pyspark.sql.pandas.types import to_arrow_schema

from src.etl.monthly_sales import (
    ITEM_FIELDS, ORDER_FIELDS, SAMPLE, accepted_lines, classify_sales, monthly_totals,
)
from src.report_qa import load_evidence


PIPELINE_VERSION = "retail-local-v1"
DEFAULT_OUTPUT = Path(__file__).resolve().parents[1] / "warehouse"
SILVER_ORDERS = "silver/orders.parquet"
SILVER_LINES = "silver/sales_lines.parquet"
GOLD_MONTHLY = "gold/monthly_sales.parquet"
REJECTED_ORDERS = "quality/orders_rejected.parquet"
REJECTED_ITEMS = "quality/items_rejected.parquet"
TABLES = {SILVER_ORDERS, SILVER_LINES, GOLD_MONTHLY, REJECTED_ORDERS, REJECTED_ITEMS}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def copy_inputs(source, bronze):
    files = [Path("orders.csv"), Path("order_items.csv"), Path("reports/questions.json")]
    files.extend(path.relative_to(source) for path in sorted((source / "reports").glob("*.md")))
    if (source / "retail").is_dir():
        files.extend(Path("retail") / name for name in (
            "products.csv", "stores.csv", "order_stores.csv", "returns.csv", "inventory.csv"
        ))
    fingerprints = {}
    for name in files:
        destination = bronze / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, destination)
        fingerprints[name.as_posix()] = digest(destination)
    return fingerprints


def count_csv(path, fields):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        if next(reader, None) != list(fields):
            raise ValueError(f"{path.name}: unexpected header")
        count = 0
        for row in reader:
            if not row:
                continue
            if len(row) != len(fields):
                raise ValueError(f"{path.name}: wrong number of fields at line {reader.line_num}")
            count += 1
        return count


def write_table(frame, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        # Desktop Windows may lack Hadoop's native filesystem helpers.
        schema = to_arrow_schema(frame.schema)
        with pq.ParquetWriter(destination, schema, compression="snappy") as writer:
            for group in batched(frame.toLocalIterator(), 2048):
                rows = [row.asDict() for row in group]
                writer.write_table(pa.Table.from_pylist(rows, schema=schema))
    else:
        # Keep the single-file contract used by the local API and batch manifests.
        with TemporaryDirectory(dir=destination.parent) as temp:
            dataset = Path(temp) / "dataset"
            frame.coalesce(1).write.parquet(str(dataset))
            part, = dataset.glob("part-*.parquet")
            part.replace(destination)

    parquet = pq.ParquetFile(destination)
    try:
        reasons = Counter()
        if "reason" in parquet.schema_arrow.names:
            for batch in parquet.iter_batches(columns=["reason"]):
                reasons.update(batch.column(0).to_pylist())
        return parquet.metadata.num_rows, dict(sorted(reasons.items()))
    finally:
        parquet.close()


def build_outputs(spark, root):
    bronze = root / "bronze"
    source_counts = {
        "orders": count_csv(bronze / "orders.csv", ORDER_FIELDS),
        "items": count_csv(bronze / "order_items.csv", ITEM_FIELDS),
    }
    load_evidence(bronze / "reports")
    orders, items = classify_sales(spark, bronze)
    orders.persist()
    items.persist()
    try:
        good_orders = orders.filter(F.col("reason").isNull()).select(*ORDER_FIELDS)
        lines = accepted_lines(items)
        bad_orders = orders.filter(F.col("reason").isNotNull()).select("order_id", "reason", "raw_record")
        bad_items = items.filter(F.col("reason").isNotNull()).select(
            "order_id", "line_number", "reason", "raw_record"
        )
        tables = {
            SILVER_ORDERS: good_orders, SILVER_LINES: lines, GOLD_MONTHLY: monthly_totals(lines),
            REJECTED_ORDERS: bad_orders, REJECTED_ITEMS: bad_items,
        }
        metrics = {}
        for name, frame in tables.items():
            count, reasons = write_table(frame, root / name)
            metrics[name] = {"rows": count, "sha256": digest(root / name)}
            if name.startswith("quality/"):
                metrics[name]["reasons"] = reasons
        for entity, good, rejected in (
            ("orders", SILVER_ORDERS, REJECTED_ORDERS), ("items", SILVER_LINES, REJECTED_ITEMS),
        ):
            if source_counts[entity] != metrics[good]["rows"] + metrics[rejected]["rows"]:
                raise ValueError(f"{entity}: input count differs from accepted plus rejected")
        return source_counts, metrics
    finally:
        items.unpersist()
        orders.unpersist()


def existing_batch(final, batch_id, fingerprints):
    manifest = json.loads((final / "manifest.json").read_text(encoding="utf-8"))
    if (manifest["batch_id"] != batch_id or manifest["input_sha256"] != fingerprints
            or set(manifest["tables"]) != TABLES):
        raise ValueError(f"Inconsistent batch manifest in {final}")
    for name, expected in fingerprints.items():
        if digest(final / "bronze" / name) != expected:
            raise ValueError(f"Damaged raw input in published batch: {name}")
    for name in TABLES:
        if digest(final / name) != manifest["tables"][name]["sha256"]:
            raise ValueError(f"Damaged table in published batch: {name}")
    return manifest


def publish(spark, source, output):
    batches = Path(output).resolve() / "batches"
    batches.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".staging-", dir=batches) as temp:
        staging = Path(temp) / "batch"
        fingerprints = copy_inputs(Path(source).resolve(), staging / "bronze")
        identity = json.dumps([PIPELINE_VERSION, fingerprints], sort_keys=True).encode("utf-8")
        batch_id = hashlib.sha256(identity).hexdigest()
        final = batches / batch_id
        reused = final.exists()
        if reused:
            manifest = existing_batch(final, batch_id, fingerprints)
        else:
            counts, tables = build_outputs(spark, staging)
            manifest = {
                "batch_id": batch_id,
                "pipeline_version": PIPELINE_VERSION,
                "ingested_at_utc": datetime.now(timezone.utc).isoformat(),
                "input_sha256": fingerprints,
                "input_rows": counts,
                "tables": tables,
            }
            (staging / "manifest.json").write_text(
                json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
            )
            try:
                staging.rename(final)
            except OSError as exc:
                if exc.errno not in (errno.EEXIST, errno.ENOTEMPTY, errno.EACCES) or not final.is_dir():
                    raise
                manifest = existing_batch(final, batch_id, fingerprints)
                reused = True
    return {**manifest, "directory": str(final), "reused": reused}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=SAMPLE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    spark = (
        SparkSession.builder.master("local[2]").appName("PublishRetailSales")
        .config("spark.sql.shuffle.partitions", "4").getOrCreate()
    )
    try:
        print(json.dumps(publish(spark, args.input, args.output), indent=2, ensure_ascii=False))
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
