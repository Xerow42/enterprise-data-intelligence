import csv
import hashlib
import json
import shutil
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from src.etl.monthly_sales import SAMPLE
from src.retail_model import COLUMNS, export, tables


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
                "unit_price_eur": Decimal(g) / q,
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
        root = Path(__file__).resolve().parents[1] / "powerbi"
        project = json.loads((root / "Northstar.pbip").read_text(encoding="utf-8"))
        dest = root / project["artifacts"][0]["report"]["path"]
        link = json.loads((dest / "definition.pbir").read_text(encoding="utf-8"))
        semantic = dest / link["datasetReference"]["byPath"]["path"]
        model = json.loads((semantic / "model.bim").read_text(encoding="utf-8"))["model"]
        names = {
            t["name"]: {c["name"] for c in t["columns"] + t.get("measures", [])}
            for t in model["tables"]
        }
        self.assertEqual(len(model["relationships"]), 9)
        pages = {json.loads(p.read_text(encoding="utf-8"))["displayName"] for p in dest.rglob("page.json")}
        self.assertEqual(pages, {"Executive Overview", "Regional and Product Performance",
                                 "Inventory and Returns", "Data Quality and Freshness"})
        self.assertEqual(sum(len(t.get("measures", [])) for t in model["tables"]), 10)
        self.assertEqual(set(names), set(COLUMNS))
        pairs = set()
        for rel in model["relationships"]:
            self.assertIn(rel["fromColumn"], names[rel["fromTable"]])
            self.assertIn(rel["toColumn"], names[rel["toTable"]])
            pairs.add((rel["fromTable"], rel["toTable"]))
        self.assertEqual(pairs, {(f, d) for f in ("Sales", "Returns", "Inventory")
                                  for d in ("Product", "Store", "Calendar")})
        for visual in dest.rglob("visual.json"):
            state = json.loads(visual.read_text(encoding="utf-8"))["visual"]["query"][
                "queryState"
            ]
            for proj in (p for role in state.values() for p in role["projections"]):
                ref = next(iter(proj["field"].values()))
                self.assertIn(
                    ref["Property"], names[ref["Expression"]["SourceRef"]["Entity"]]
                )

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

    def test_seven_csv_tables_and_empty_headers(self):
        dest = self.root / "export"
        returns = self.batch / "bronze/retail/returns.csv"
        header = returns.read_text(encoding="utf-8-sig").splitlines()[0]
        returns.write_text(header + "\n", encoding="utf-8")
        export(self.batch, dest)
        self.assertEqual({p.stem for p in dest.glob("*.csv")}, set(COLUMNS))
        for name, columns in COLUMNS.items():
            with (dest / f"{name}.csv").open(encoding="utf-8-sig", newline="") as stream:
                reader = csv.DictReader(stream)
                self.assertEqual(reader.fieldnames, list(columns))
                rows = list(reader)
                if name == "Returns":
                    self.assertEqual(rows, [])
                elif name == "Sales":
                    self.assertEqual(sum(Decimal(r["sales_before_refunds_eur"]) for r in rows), Decimal("80.00"))
        with self.assertRaises(FileExistsError):
            export(self.batch, dest)
