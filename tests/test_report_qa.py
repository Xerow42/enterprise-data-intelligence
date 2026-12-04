import json
import shutil
import tempfile
import unittest
from pathlib import Path

from src.report_qa import DEFAULT_REPORTS, answer_question, load_evidence


class ReportEvidenceTest(unittest.TestCase):
    def test_supported_answer_quotes_the_named_section(self):
        result = answer_question(load_evidence(DEFAULT_REPORTS), "QUI VERIFIE LA RESERVE A LILLE ?")
        self.assertEqual(result["status"], "answered")
        source = result["citations"][0]
        self.assertEqual(source, {"document": "stock-lille.md", "section": "Contrôle de réserve"})
        text = (DEFAULT_REPORTS / source["document"]).read_text(encoding="utf-8")
        self.assertIn(result["answer"], text.split("## Contrôle de réserve")[1].split("##")[0])

    def test_unknown_location_negation_and_numeric_questions_abstain(self):
        evidence = load_evidence(DEFAULT_REPORTS)
        for question in (
            "", "Qui vérifie la réserve à Paris ?", "Qui ne vérifie pas la réserve à Lille ?",
            "Quel est le chiffre d'affaires en janvier ?", "Qui vérifie la réserve à Lille le dimanche ?",
        ):
            with self.subTest(question=question):
                self.assertEqual(answer_question(evidence, question), {
                    "status": "insufficient_evidence", "answer": "Preuves insuffisantes.", "citations": [],
                })

    def test_removed_evidence_prevents_a_previously_supported_answer(self):
        with tempfile.TemporaryDirectory() as temp:
            reports = Path(temp) / "reports"
            shutil.copytree(DEFAULT_REPORTS, reports)
            (reports / "stock-lille.md").write_text("# Rapport\n## Contrôle de réserve\nÀ réviser.\n", encoding="utf-8")
            result = answer_question(load_evidence(reports), "Qui vérifie la réserve à Lille ?")
        self.assertEqual(result["status"], "insufficient_evidence")
        self.assertEqual(result["citations"], [])

    def test_ambiguous_question_with_two_passages_abstains(self):
        with tempfile.TemporaryDirectory() as temp:
            reports = Path(temp) / "reports"
            shutil.copytree(DEFAULT_REPORTS, reports)
            catalog = reports / "questions.json"
            entries = json.loads(catalog.read_text(encoding="utf-8"))
            entries[1]["questions"].append(entries[0]["questions"][0])
            catalog.write_text(json.dumps(entries), encoding="utf-8")
            result = answer_question(load_evidence(reports), entries[0]["questions"][0])
        self.assertEqual(result["status"], "insufficient_evidence")
        self.assertEqual(result["citations"], [])
