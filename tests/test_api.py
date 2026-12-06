import json
import shutil
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
from fastapi.testclient import TestClient

from src.api import create_app, passages
from src.document_answer import answer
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
        data = self.client.post(
            "/chat", json={"question": "Qui contrôle la réserve du magasin de Lille ?"}
        ).json()
        self.assertIn(data["answer"], self.client.get(data["citations"][0]["url"]).text)
        self.assertEqual(
            self.client.get(
                hits[0]["url"].replace("stock-lille.md", "questions.json")
            ).status_code,
            404,
        )

    def test_server_month_filter(self):
        self.assertEqual(
            len(self.client.get("/kpis?month=2026-01").json()["months"]), 1
        )
        self.assertEqual(self.client.get("/kpis?month=2026-02").json()["months"], [])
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

    def test_model_must_return_verbatim_source(self):
        import httpx

        question = "Comment fonctionne le contrôle de réserve du magasin ?"
        expected = passages(DEFAULT_REPORTS, question)[0][3]
        for quote, status in [
            (expected, "answered"),
            ("Un résultat inventé.", "insufficient_evidence"),
        ]:

            def reply(request, citation=quote):
                content = json.dumps({"index": 0, "citation": citation})
                return httpx.Response(200, json={"message": {"content": content}})

            with httpx.Client(transport=httpx.MockTransport(reply)) as client:
                result = answer(
                    DEFAULT_REPORTS, question, passages, client, "test-model"
                )
            self.assertEqual(result["status"], status)

    def test_configured_model_does_not_bypass_retrieval_for_reviewed_question(self):
        import httpx

        question = "Qui contrôle la réserve du magasin de Lille ?"
        with httpx.Client(transport=httpx.MockTransport(
            lambda request: httpx.Response(503)
        )) as client:
            response = answer(DEFAULT_REPORTS, question, passages, client, "test-model")
        self.assertEqual(response["status"], "insufficient_evidence")
        self.assertEqual(response["citations"], [])

    def test_scope_guard_keeps_locations_numbers_and_time_in_scope(self):
        from src.document_answer import matches_scope

        passage = "À Lille, le responsable de rayon vérifie la réserve."
        for question in (
            "Et à paris ?",
            "Et à Rabat ?",
            "Le lundi ?",
            "Combien de fois ?",
            "En 2027 ?",
        ):
            with self.subTest(question=question):
                self.assertFalse(matches_scope(question, passage))
        self.assertTrue(matches_scope("Qui vérifie la réserve à lille ?", passage))
