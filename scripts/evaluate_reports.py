"""Score cited answers and abstentions on a fixed set of synthetic questions."""

import argparse
import csv
import json
import os
from pathlib import Path
from time import perf_counter

from src.report_qa import DEFAULT_MODEL, DEFAULT_REPORTS, answer, normalized, sections

FIXTURES = Path(__file__).resolve().parents[1] / "tests/fixtures"


def evaluate(reports, fixture, model):
    results = []
    with fixture.open(encoding="utf-8-sig", newline="") as stream:
        for case in csv.DictReader(stream):
            start = perf_counter()
            response = answer(reports, case["question"], model=model)
            elapsed = perf_counter() - start
            if response["status"] == "model_unavailable":
                raise RuntimeError("The local Ollama model is unavailable. Restart it before scoring.")
            correct = response["status"] == "insufficient_evidence" and not case["section"]
            if response["status"] == "answered":
                citation = response["citations"][0]
                passage = sections(reports / citation["document"])[citation["section"]]
                correct = (
                    citation["section"] == case["section"]
                    and response["answer"] in passage
                    and normalized(case["required_text"]) in normalized(response["answer"])
                )
            results.append({
                "question": case["question"], "expected_section": case["section"],
                "correct": bool(correct), **response, "seconds": round(elapsed, 3),
            })
    return {"model": model, "fixture": fixture.name, "correct": sum(r["correct"] for r in results), "cases": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=os.environ.get("NORTHSTAR_OLLAMA_MODEL") or DEFAULT_MODEL)
    parser.add_argument("--reports", type=Path, default=DEFAULT_REPORTS)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--holdout", action="store_true", help="Use the second fixed set of questions")
    group.add_argument("--cases", type=Path, help="Evaluate a separate CSV of questions")
    args = parser.parse_args()
    fixture = args.cases or FIXTURES / ("report_holdout.csv" if args.holdout else "report_eval.csv")
    print(json.dumps(evaluate(args.reports, fixture, args.model), ensure_ascii=False, indent=2))
