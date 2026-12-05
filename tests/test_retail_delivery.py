import hashlib
import json
import shutil
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pyarrow as pa
import pyarrow.parquet as pq

from cloud.upload_raw import upload
from scripts.build_powerbi import build
from src.etl.monthly_sales import SAMPLE
from src.retail_model import tables


class RetailDelivery(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.batch = self.root / ("a" * 64)
        raw = self.batch / "bronze"
        shutil.copytree(SAMPLE, raw)
        sales = [
            ("ORD-001", 1, "P01", 2, "40.00", "5.00", date(2026, 1, 31)),
            ("ORD-001", 2, "P02", 1, "15.00", "0.00", date(2026, 1, 31)),
            ("ORD-002", 1, "P03", 3, "30.00", "0.00", date(2026, 2, 1)),
        ]
        rows = [
            {
                "order_id": o,
                "line_number": l,
                "product_id": p,
                "quantity": q,
                "gross_sales_eur": Decimal(g),
                "line_discount_eur": Decimal(d),
                "sales_before_refunds_eur": Decimal(g) - Decimal(d),
                "order_date": t,
            }
            for o, l, p, q, g, d, t in sales
        ]
        (self.batch / "silver").mkdir()
        pq.write_table(
            pa.Table.from_pylist(rows), self.batch / "silver/sales_lines.parquet"
        )
        inputs = {
            p.relative_to(raw).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in raw.rglob("*")
            if p.is_file()
        }
        m = {
            "batch_id": self.batch.name,
            "ingested_at_utc": "2026-01-01T00:00:00+00:00",
            "input_sha256": inputs,
            "tables": {"quality/orders_rejected.parquet": {"rows": 0}},
        }
        (self.batch / "manifest.json").write_text(json.dumps(m))

    def test_project_model_and_visual_bindings(self):
        dest = self.root / "project"
        build(self.batch, dest)
        model = json.loads(
            (dest / "Northstar.SemanticModel/model.bim").read_text(encoding="utf-8")
        )["model"]
        names = {
            t["name"]: {c["name"] for c in t["columns"] + t.get("measures", [])}
            for t in model["tables"]
        }
        self.assertEqual(len(model["relationships"]), 9)
        self.assertEqual(len(list(dest.rglob("page.json"))), 4)
        for visual in dest.rglob("visual.json"):
            state = json.loads(visual.read_text(encoding="utf-8"))["visual"]["query"][
                "queryState"
            ]
            for proj in state["Values"]["projections"]:
                ref = next(iter(proj["field"].values()))
                self.assertIn(
                    ref["Property"], names[ref["Expression"]["SourceRef"]["Entity"]]
                )
        with self.assertRaises(FileExistsError):
            build(self.batch, dest)

    def test_returns_match_the_sale_and_inventory_uses_observations(self):
        data = tables(self.batch)
        ret = data["Returns"][0]
        self.assertEqual(
            (ret["product_id"], ret["store_id"], ret["returned_qty"]), ("P01", "S01", 1)
        )
        self.assertEqual(sum(r["available_qty"] == 0 for r in data["Inventory"]), 1)
        returns = self.batch / "bronze/retail/returns.csv"
        with returns.open("a") as stream:
            stream.write("R02,ORD-001,1,2026-02-03,2\n")
        with self.assertRaisesRegex(ValueError, "quantity"):
            tables(self.batch)

    def test_upload_checks_hashes_before_any_write(self):
        client = Mock()
        preview = upload(self.batch, "example", "000000000000")
        self.assertEqual(len(preview["keys"]), 10)
        sent = upload(self.batch, "example", "000000000000", client)
        self.assertEqual(sent["keys"], preview["keys"])
        self.assertEqual(client.put_object.call_count, 10)
        (self.batch / "bronze/orders.csv").write_text("changed")
        client.reset_mock()
        with self.assertRaisesRegex(ValueError, "changed"):
            upload(self.batch, "example", "000000000000", client)
        client.put_object.assert_not_called()
