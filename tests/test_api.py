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
from fastapi.testclient import TestClient

from src.api import create_app
from src.report_qa import DEFAULT_REPORTS


class ReportsAPI(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        root = Path(workspace.name)
        self.client = TestClient(create_app(root, root / "dist"))
        self.addCleanup(self.client.close)
        self.batch = root / "batches" / ("a" * 64)
        shutil.copytree(DEFAULT_REPORTS, self.batch / "bronze/reports")
        stamp = {
            "batch_id": self.batch.name,
            "ingested_at_utc": "2026-01-02T00:00:00+00:00",
            "pipeline_version": "test",
        }
        (self.batch / "manifest.json").write_text(json.dumps(stamp))
        (self.batch / "gold").mkdir()
        pq.write_table(
            pa.Table.from_pylist(
                [
                    {
                        "order_month": date(2026, 1, 1),
                        "net_sales_before_refunds_eur": Decimal("50.00"),
                    }
                ]
            ),
            self.batch / "gold/monthly_sales.parquet",
        )

    def test_health_and_gold(self):
        self.assertEqual(self.client.get("/health").json()["batch_id"], self.batch.name)
        data = self.client.get("/kpis").json()
        self.assertEqual(data["months"][0]["net_sales_before_refunds_eur"], "50.00")
        self.assertEqual(data["months"][0]["order_month"], "2026-01-01")

    def test_search_chat_and_immutable_source(self):
        hits = self.client.get("/reports/search", params={"q": "réserve Lille"}).json()[
            "results"
        ]
        self.assertEqual(hits[0]["section"], "Contrôle de réserve")
        self.assertIn(hits[0]["text"], self.client.get(hits[0]["url"]).text)
        quote = hits[0]["text"]
        with patch("src.report_qa.select_quote", return_value={"index": 0, "citation": quote}):
            data = self.client.post("/chat", json={"question": "Qui vérifie la réserve à Lille ?"}).json()
        source = data["citations"][0]["url"]
        newer = self.batch.with_name("b" * 64)
        shutil.copytree(self.batch, newer)
        (newer / "manifest.json").write_text(json.dumps({
            "batch_id": newer.name, "ingested_at_utc": "2026-03-03T00:00:00+00:00", "pipeline_version": "test",
        }))
        (newer / "bronze/reports/stock-lille.md").write_text("# Rapport\n## Stock\nNouveau texte.", encoding="utf-8")
        self.assertEqual(self.client.get("/health").json()["batch_id"], newer.name)
        self.assertIn(data["answer"], self.client.get(source).text)
        self.assertEqual(self.client.get(source.replace("stock-lille.md", "notes.json")).status_code, 404)

    def test_search_and_chat_links_preserve_the_report_filename(self):
        filename = "réserve #2%.md"
        quote = "À Brest, le quai réceptionne les palettes vertes."
        (self.batch / "bronze/reports" / filename).write_text("# Quai\n## Palettes\n" + quote, encoding="utf-8")
        hits = self.client.get("/reports/search", params={"q": "palettes Brest"}).json()["results"]
        with patch("src.report_qa.select_quote", return_value={"index": 0, "citation": quote}):
            answer = self.client.post("/chat", json={"question": "Qui réceptionne les palettes à Brest ?"}).json()
        link = answer["citations"][0]
        self.assertEqual((link["document"], link["url"]), (filename, hits[0]["url"]))
        self.assertIn("%23", link["url"])
        self.assertIn(quote, self.client.get(link["url"]).text)

    def test_server_month_filter(self):
        self.assertEqual(
            len(self.client.get("/kpis?month=2026-01").json()["months"]), 1
        )
        self.assertEqual(self.client.get("/kpis?month=2026-02").json()["months"], [])
        self.assertEqual(self.client.get("/kpis?month=0001-01").json()["months"], [])
        self.assertEqual(self.client.get("/kpis?month=0000-01").status_code, 422)
        self.assertEqual(self.client.get("/kpis?month=2026-13").status_code, 422)

    def test_empty_unavailable_invalid(self):
        self.assertEqual(
            self.client.post("/chat", json={"question": ""}).status_code, 422
        )
        self.assertEqual(
            self.client.get("/reports/search", params={"q": "xyz"}).json()["results"],
            [],
        )
        (self.batch / "manifest.json").unlink()
        self.assertEqual(self.client.get("/kpis").status_code, 503)
