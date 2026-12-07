import csv
import json
import shutil
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import pyarrow as pa
import pyarrow.parquet as pq
from pyspark.sql import SparkSession

from src.etl.monthly_sales import SAMPLE, annotate_orders, euro_amount, positive_integer
from src.pipeline import publish


def append_rows(path, rows):
    with path.open("a", encoding="utf-8", newline="") as stream:
        csv.writer(stream).writerows(rows)


class PublishedBatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        cls.source = cls.root / "input"
        cls.output = cls.root / "output"
        shutil.copytree(SAMPLE, cls.source)
        append_rows(cls.source / "orders.csv", [
            ("BAD-DATE", "2026-02-30"), ("TWIN", "2026-02-02"), ("TWIN", "2026-02-03"),
            ("NEXT", "2027-01-15"),
        ])
        append_rows(cls.source / "order_items.csv", [
            ("NEXT", 1, "P04", 2, "7.25", "0.51"),
            ("ORD-001", 3, "P05", -1, "2.00", "0.00"),
            ("ORD-002", 2, "P06", 1, "1.00", "1.25"),
            ("MISSING", 1, "P07", 1, "1.00", "0.00"),
            ("TWIN", 1, "P08", 1, "2.00", "0.00"),
            ("BAD-DATE", 1, "P09", 1, "3.00", "0.00"),
            ("ORD-001", 4, "P10", 1, "8.00", "0.00"),
            ("ORD-001", "04", "P11", 2, "8.00", "0.00"),
            ("ORD-002", 3, "P12", 1, "1.001", "0.00"),
            ("", 1, "P13", 1, "2.00", "0.00"),
            ("ORD-001", 7, "P14", "2147483648", "2.00", "0.00"),
        ])
        cls.spark = (
            SparkSession.builder.master("local[2]").appName("RetailBatchTest")
            .config("spark.sql.shuffle.partitions", "2").getOrCreate()
        )
        cls.addClassCleanup(cls.spark.stop)
        cls.result = publish(cls.spark, cls.source, cls.output)
        cls.batch = Path(cls.result["directory"])

    def test_parquet_gold_keeps_cents_and_calendar_year(self):
        gold = pq.read_table(self.batch / "gold/monthly_sales.parquet")
        money = gold.schema.field("net_sales_before_refunds_eur").type
        self.assertTrue(pa.types.is_decimal(money))
        self.assertEqual(money.scale, 2)
        self.assertTrue(pa.types.is_date32(gold.schema.field("order_month").type))
        values = [(r["order_month"], r["net_sales_before_refunds_eur"], r["gross_sales_eur"],
                   r["discounts_eur"], r["orders_with_sales"], r["units_sold"]) for r in gold.to_pylist()]
        self.assertEqual(values, [
            (date(2026, 1, 1), Decimal("50.00"), Decimal("55.00"), Decimal("5.00"), 1, 3),
            (date(2026, 2, 1), Decimal("30.00"), Decimal("30.00"), Decimal("0.00"), 1, 3),
            (date(2027, 1, 1), Decimal("13.99"), Decimal("14.50"), Decimal("0.51"), 1, 2),
        ])

    def test_calendar_date_rule(self):
        raw = self.spark.sql("""
            SELECT * FROM VALUES ('A','2024-02-29'), ('B','2026-02-29'),
                ('C','0000-01-01'), ('D','2026-2-01') AS t(order_id, order_date)
        """)
        actual = {row.order_id: row.reason for row in annotate_orders(raw).collect()}
        self.assertEqual(actual, {"A": None, "B": "invalid_order_date",
                                  "C": "invalid_order_date", "D": "invalid_order_date"})

    def test_integer_parser_does_not_round_or_overflow(self):
        raw = self.spark.sql("SELECT * FROM VALUES ('001'),('1.5'),('2147483648') AS t(value)")
        actual = raw.select("value", positive_integer("value").alias("parsed")).collect()
        self.assertEqual({r.value: r.parsed for r in actual}, {"001": 1, "1.5": None, "2147483648": None})

    def test_money_parser_rejects_excess_precision(self):
        raw = self.spark.sql("SELECT * FROM VALUES ('0.01'),('4.321'),('1e2') AS t(value)")
        actual = raw.select("value", euro_amount("value").alias("parsed")).collect()
        self.assertEqual({r.value: r.parsed for r in actual}, {"0.01": Decimal("0.01"), "4.321": None, "1e2": None})

    def test_reject_logs_account_for_every_input_and_preserve_original_values(self):
        tables = self.result["tables"]
        self.assertEqual(self.result["input_rows"], {"orders": 6, "items": 14})
        self.assertEqual(tables["silver/orders.parquet"]["rows"], 3)
        self.assertEqual(tables["silver/sales_lines.parquet"]["rows"], 4)
        self.assertEqual(tables["quality/orders_rejected.parquet"]["reasons"],
                         {"duplicate_order_id": 2, "invalid_order_date": 1})
        self.assertEqual(tables["quality/items_rejected.parquet"]["reasons"], {
            "invalid_quantity": 2, "invalid_discount": 1, "unknown_order_id": 3,
            "duplicate_line_key": 2, "invalid_unit_price": 1, "missing_order_id": 1,
        })
        rejects = pq.read_table(self.batch / "quality/items_rejected.parquet").to_pylist()
        self.assertTrue(any(json.loads(r["raw_record"])["quantity"] == "-1" for r in rejects))

    def test_identical_replay_reuses_the_same_snapshot(self):
        replay = publish(self.spark, self.source, self.output)
        self.assertTrue(replay["reused"])
        self.assertFalse(self.result["reused"])
        for field in ("batch_id", "directory", "ingested_at_utc", "tables"):
            self.assertEqual(replay[field], self.result[field])
        self.assertEqual((self.batch / "bronze/orders.csv").read_bytes(), (self.source / "orders.csv").read_bytes())

    def test_changed_snapshot_is_separate_and_empty_tables_are_readable(self):
        with tempfile.TemporaryDirectory() as temp:
            clean = Path(temp) / "input"
            shutil.copytree(self.source, clean)
            for name in ("orders.csv", "order_items.csv"):
                header = (clean / name).read_text(encoding="utf-8").splitlines()[0]
                (clean / name).write_text(header + "\n", encoding="utf-8")
            result = publish(self.spark, clean, self.output)
        self.assertNotEqual(self.result["batch_id"], result["batch_id"])
        self.assertEqual(pq.read_table(Path(result["directory"]) / "gold/monthly_sales.parquet").num_rows, 0)
        self.assertEqual(pq.read_table(self.batch / "gold/monthly_sales.parquet").num_rows, 3)

    def test_malformed_csv_does_not_publish_a_partial_batch(self):
        with tempfile.TemporaryDirectory() as temp:
            broken = Path(temp) / "input"
            shutil.copytree(self.source, broken)
            append_rows(broken / "orders.csv", [("EXTRA", "2026-01-01", "unexpected")])
            dest = Path(temp) / "output"
            with self.assertRaisesRegex(ValueError, "wrong number of fields"):
                publish(self.spark, broken, dest)
            self.assertEqual(list((dest / "batches").iterdir()), [])

    def test_incomplete_published_batch_is_detected_on_replay(self):
        with tempfile.TemporaryDirectory() as temp:
            copy = Path(temp) / "batches" / self.result["batch_id"]
            shutil.copytree(self.batch, copy)
            (copy / "gold/monthly_sales.parquet").unlink()
            with self.assertRaisesRegex(ValueError, "Incomplete published batch"):
                publish(self.spark, self.source, Path(temp))

    def test_only_approved_input_types_affect_the_batch(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "source"
            shutil.copytree(self.source, source)
            (source / "reports/notes.json").write_text("{}", encoding="utf-8")
            self.assertTrue(publish(self.spark, source, self.output)["reused"])

    def test_interrupted_publication_preserves_previous_batch(self):
        def interrupted(_spark, staging):
            (staging / "partial").write_text("in progress")
            raise RuntimeError("interrupted")

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            baseline = root / "warehouse/batches" / self.batch.name
            shutil.copytree(self.batch, baseline)
            shutil.copytree(self.source, root / "input")
            append_rows(root / "input/orders.csv", [("NEW", "2026-03-02")])
            with patch("src.pipeline.build_outputs", interrupted), self.assertRaisesRegex(RuntimeError, "interrupted"):
                publish(None, root / "input", root / "warehouse")
            self.assertEqual(list(baseline.parent.iterdir()), [baseline])
            self.assertEqual(json.loads((baseline / "manifest.json").read_text())["batch_id"], self.batch.name)
