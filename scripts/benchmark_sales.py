"""Generate a known 100,000-line fixture, publish it and verify the published totals."""

import argparse
import csv
import json
import platform
import shutil
import tempfile
import time
from datetime import date
from decimal import Decimal
from pathlib import Path

import pyarrow.parquet as pq
from pyspark.sql import SparkSession

from src.etl.monthly_sales import ITEM_FIELDS, ORDER_FIELDS, SAMPLE
from src.pipeline import publish


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--orders", type=int, default=50_000)
    args = parser.parse_args()
    if args.orders < 2:
        parser.error("--orders must be at least 2")
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        source = root / "input"
        shutil.copytree(SAMPLE / "reports", source / "reports")
        with (
            (source / "orders.csv").open("w", encoding="utf-8", newline="") as orders,
            (source / "order_items.csv").open("w", encoding="utf-8", newline="") as items,
        ):
            orders_writer, items_writer = csv.writer(orders), csv.writer(items)
            orders_writer.writerow(ORDER_FIELDS)
            items_writer.writerow(ITEM_FIELDS)
            for number in range(args.orders):
                order_id = f"BENCH-{number:07}"
                orders_writer.writerow((order_id, "2026-01-31" if number % 2 == 0 else "2026-02-01"))
                items_writer.writerow((order_id, 1, "P01", 2, "8.25", "0.50"))
                items_writer.writerow((order_id, 2, "P02", 1, "4.00", "0.00"))
        spark = (
            SparkSession.builder.master("local[2]").appName("RetailBenchmark")
            .config("spark.sql.shuffle.partitions", "4").getOrCreate()
        )
        try:
            started = time.perf_counter()
            result = publish(spark, source, root / "warehouse")
            runtime = time.perf_counter() - started
            rows = pq.read_table(Path(result["directory"]) / "gold/monthly_sales.parquet").to_pylist()
            actual = {r["order_month"]: r["net_sales_before_refunds_eur"] for r in rows}
            expected = {
                date(2026, 1, 1): Decimal("20.00") * ((args.orders + 1) // 2),
                date(2026, 2, 1): Decimal("20.00") * (args.orders // 2),
            }
            if actual != expected or result["tables"]["silver/sales_lines.parquet"]["rows"] != 2 * args.orders:
                raise RuntimeError("Benchmark output did not reconcile with the generated fixture")
            print(json.dumps({
                "order_lines": 2 * args.orders, "monthly_net_eur": {str(k): str(v) for k, v in actual.items()},
                "publish_seconds": round(runtime, 2), "spark": spark.version, "master": spark.sparkContext.master,
                "python": platform.python_version(), "os": platform.system(), "machine": platform.machine(),
            }, indent=2))
        finally:
            spark.stop()


if __name__ == "__main__":
    main()
