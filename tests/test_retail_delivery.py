import csv
import hashlib
import json
import re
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
        def read_json(path):
            return json.loads(path.read_text(encoding="utf-8-sig"))

        project = read_json(root / "Northstar.pbip")
        dest = root / project["artifacts"][0]["report"]["path"]
        link = read_json(dest / "definition.pbir")
        semantic = dest / link["datasetReference"]["byPath"]["path"]
        columns, measures, hierarchies, variations = {}, {}, {}, {}
        auxiliary = set()
        relations = []
        definition = semantic / "definition"
        if (definition / "model.tmdl").is_file():
            # Read the declaration subset used by this project's TMDL model.
            # Quoted names may contain spaces; declarations are tab-indented.
            identifier = r"(?:'(?:(?:'')|[^'])*'|[^\s=]+)"
            def unquote(name):
                return name[1:-1].replace("''", "'") if name.startswith("'") else name

            def declarations(text, kind, indent):
                return [unquote(m.group(1)) for m in re.finditer(
                    rf"(?m)^{indent}{kind} ({identifier})(?=\s|$)", text)]

            for path in (definition / "tables").glob("*.tmdl"):
                text = path.read_text(encoding="utf-8-sig")
                table, = declarations(text, "table", "")
                self.assertNotIn(table, columns)
                columns[table] = set(declarations(text, "column", "\t"))
                measures[table] = set(declarations(text, "measure", "\t"))
                for block in re.split(r"(?m)^\thierarchy ", text)[1:]:
                    hierarchy = unquote(re.match(identifier, block).group())
                    levels = block.split("\n\tpartition ", 1)[0]
                    hierarchies[table, hierarchy] = set(declarations(levels, "level", "\t\t"))
                for block in re.split(r"(?m)^\tcolumn ", text)[1:]:
                    column = unquote(re.match(identifier, block).group())
                    for variation in re.split(r"(?m)^\t\tvariation ", block)[1:]:
                        name = unquote(re.match(identifier, variation).group())
                        target = re.search(r"(?m)^\t\t\tdefaultHierarchy: (.+)$", variation)
                        self.assertIsNotNone(target)
                        target_table, target_hierarchy = target.group(1).split(".", 1)
                        variations[table, column, name] = (unquote(target_table), unquote(target_hierarchy))
                if (table.startswith(("LocalDateTable_", "DateTableTemplate_"))
                        and re.search(r"(?m)^\tisHidden$", text)
                        and re.search(r"(?m)^\tannotation __PBI_(?:LocalDateTable|TemplateDateTable) = true$", text)):
                    auxiliary.add(table)
            refs = declarations((definition / "model.tmdl").read_text(encoding="utf-8-sig"), "ref table", "")
            self.assertEqual(set(refs), set(columns))
            text = (definition / "relationships.tmdl").read_text(encoding="utf-8-sig")
            for block in re.split(r"(?m)^relationship ", text)[1:]:
                endpoints = []
                for key in ("fromColumn", "toColumn"):
                    value = re.search(rf"(?m)^\t{key}: (.+)$", block)
                    self.assertIsNotNone(value)
                    table, column = value.group(1).split(".", 1)
                    endpoints.append((unquote(table), unquote(column)))
                relations.append(tuple(endpoints))
        else:
            model = read_json(semantic / "model.bim")["model"]
            for table in model["tables"]:
                name = table["name"]
                columns[name] = {c["name"] for c in table["columns"]}
                measures[name] = {m["name"] for m in table.get("measures", [])}
            relations = [((r["fromTable"], r["fromColumn"]),
                          (r["toTable"], r["toColumn"])) for r in model["relationships"]]

        self.assertEqual(set(columns) - auxiliary, set(COLUMNS))
        self.assertEqual(sum(map(len, measures.values())), 10)
        self.assertEqual(measures["Sales"], {
            "Net sales EUR", "Gross sales EUR", "Discounts EUR", "Orders", "Units sold",
            "Average basket EUR", "Returned units", "Return rate", "Stockout rate", "Rejected rows",
        })
        expected = set()
        for fact, date_column in (("Sales", "order_date"), ("Returns", "return_date"),
                                  ("Inventory", "date")):
            expected.update({((fact, date_column), ("Calendar", "date")),
                             ((fact, "product_id"), ("Product", "product_id")),
                             ((fact, "store_id"), ("Store", "store_id"))})
        business = []
        for source, target in relations:
            self.assertIn(source[1], columns[source[0]])
            self.assertIn(target[1], columns[target[0]])
            if source[0] not in auxiliary and target[0] not in auxiliary:
                business.append((source, target))
            else:
                self.assertIn(target[0], auxiliary)
                self.assertEqual(source, ("Calendar", "date"))
                self.assertEqual(target[1], "Date")
        self.assertEqual(len(business), 9)
        self.assertEqual(set(business), expected)
        pages = [read_json(p)["displayName"] for p in dest.rglob("page.json")]
        self.assertCountEqual(pages, ["Executive Overview", "Regional and Product Performance",
                                      "Inventory and Returns", "Data Quality and Freshness"])
        visuals = list(dest.rglob("visual.json"))
        self.assertTrue(visuals)
        for path in visuals:
            visual = read_json(path)["visual"]
            if visual["visualType"] == "textbox":
                continue
            state = visual["query"]["queryState"]
            projections = [p for role in state.values() for p in role["projections"]]
            self.assertTrue(projections, str(path))
            for proj in projections:
                kind, ref = next(iter(proj["field"].items()))
                if kind in ("Column", "Measure"):
                    entity = ref["Expression"]["SourceRef"]["Entity"]
                    self.assertIn(ref["Property"], (columns if kind == "Column" else measures)[entity], str(path))
                elif kind == "HierarchyLevel":
                    hierarchy = ref["Expression"]["Hierarchy"]
                    expr = hierarchy["Expression"]
                    if "PropertyVariationSource" in expr:
                        variation = expr["PropertyVariationSource"]
                        entity = variation["Expression"]["SourceRef"]["Entity"]
                        self.assertIn(variation["Property"], columns[entity])
                        table, name = variations[entity, variation["Property"], variation["Name"]]
                        self.assertEqual(name, hierarchy["Hierarchy"])
                    else:
                        table, name = expr["SourceRef"]["Entity"], hierarchy["Hierarchy"]
                    self.assertIn(ref["Level"], hierarchies[table, name], str(path))
                else:
                    self.fail(f"Unsupported visual binding {kind}: {path}")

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
