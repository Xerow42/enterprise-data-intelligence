"""Score the local document assistant against predefined source and abstention cases."""

import argparse
import csv
import json
import os
from pathlib import Path
from time import perf_counter

from src.api import passages
from src.document_answer import answer
from src.report_qa import DEFAULT_REPORTS, normalized, sections


def evaluate(holdout=False):
    results = []
    fixture = Path(__file__).resolve().parents[1] / (
        "tests/fixtures/report_holdout.csv"
        if holdout
        else "tests/fixtures/report_eval.csv"
    )
    with fixture.open(encoding="utf-8", newline="") as stream:
        for case in csv.DictReader(stream):
            start = perf_counter()
            response = answer(DEFAULT_REPORTS, case["question"], passages)
            elapsed = perf_counter() - start
            if response["status"] == "model_unavailable":
                raise RuntimeError("The configured Ollama model is unavailable. Restart it before scoring.")
            correct = (
                response["status"] == "insufficient_evidence" and not case["section"]
            )
            if response["status"] == "answered":
                citation = response["citations"][0]
                passage = sections(DEFAULT_REPORTS / citation["document"])[
                    citation["section"]
                ]
                correct = (
                    citation["section"] == case["section"]
                    and response["answer"] in passage
                    and normalized(case["required_text"])
                    in normalized(response["answer"])
                )
            results.append(
                {
                    "question": case["question"],
                    "correct": bool(correct),
                    "status": response["status"],
                    "answer": response["answer"],
                    "citations": response["citations"],
                    "seconds": round(elapsed, 3),
                }
            )
    return {
        "model": os.environ.get("NORTHSTAR_OLLAMA_MODEL"),
        "correct": sum(r["correct"] for r in results),
        "cases": results,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--model", action="store_true", help="Require the configured local Ollama model"
    )
    parser.add_argument(
        "--holdout", action="store_true", help="Use the separate evaluation questions"
    )
    args = parser.parse_args()
    if args.model and not os.environ.get("NORTHSTAR_OLLAMA_MODEL"):
        parser.error("Set NORTHSTAR_OLLAMA_MODEL")
    print(json.dumps(evaluate(args.holdout), ensure_ascii=False, indent=2))
