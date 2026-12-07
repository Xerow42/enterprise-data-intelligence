import json
import tempfile
import unittest
from pathlib import Path

import httpx

from src.report_qa import DEFAULT_REPORTS, answer, matches_scope, passages, sections


class ReportEvidenceTest(unittest.TestCase):
    def respond(self, reports, question, choice):
        def reply(request):
            payload = json.loads(request.content)
            self.assertEqual(request.url.host, "127.0.0.1")
            self.assertEqual(payload["model"], "test-model")
            self.assertEqual(json.loads(payload["messages"][1]["content"])["question"], question)
            return httpx.Response(200, json={"message": {"content": json.dumps(choice)}})

        with httpx.Client(transport=httpx.MockTransport(reply)) as client:
            return answer(reports, question, client=client, model="test-model")

    def test_new_document_quotes_the_exact_section(self):
        with tempfile.TemporaryDirectory() as temp:
            reports = Path(temp)
            quote = "À Brest, le quai réceptionne les palettes vertes."
            (reports / "quai.md").write_text("# Quai\n## Palettes\n" + quote, encoding="utf-8")
            result = self.respond(reports, "Qui réceptionne les palettes à Brest ?", {"index": 0, "citation": quote})
            self.assertEqual(result["status"], "answered")
            self.assertEqual(result["answer"], quote)
            self.assertEqual(result["citations"], [{"document": "quai.md", "section": "Palettes"}])

    def test_selection_must_name_a_real_passage_and_quote(self):
        question = "Qui vérifie la réserve à Lille ?"
        quote = passages(DEFAULT_REPORTS, question)[0].text
        choices = [{}, [], {"index": 0, "citation": "Le texte a été inventé."}]
        choices.extend({"index": i, "citation": quote} for i in [True, -1, 12])
        for choice in choices:
            with self.subTest(choice=choice):
                result = self.respond(DEFAULT_REPORTS, question, choice)
                self.assertEqual((result["status"], result["citations"]), ("insufficient_evidence", []))
        result = self.respond(DEFAULT_REPORTS, "Qui vérifie la réserve à Paris ?", {"index": 0, "citation": quote})
        self.assertEqual(result["status"], "insufficient_evidence")

    def test_model_failure_and_absent_evidence_are_distinct(self):
        with httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(503))) as client:
            for question, status in [("Qui vérifie la réserve à Lille ?", "model_unavailable"), ("xyz", "insufficient_evidence")]:
                result = answer(DEFAULT_REPORTS, question, client=client)
                self.assertEqual((result["status"], result["citations"]), (status, []))

    def test_location_time_and_quantities_must_be_supported(self):
        quote = "À Lille, le responsable de rayon vérifie la réserve."
        for question in ("Qui vérifie la réserve à Paris ?", "Le lundi ?", "Combien de fois ?", "En 2027 ?"):
            with self.subTest(question=question):
                self.assertFalse(matches_scope(question, quote))
        self.assertTrue(matches_scope("Qui vérifie la réserve à Lille ?", quote))
