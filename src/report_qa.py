"""Look up reviewed questions in the approved operations reports."""

import argparse
import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path


DEFAULT_REPORTS = Path(__file__).resolve().parents[1] / "data" / "sample" / "reports"


def normalized(text):
    folded = unicodedata.normalize("NFKD", text.casefold())
    letters = "".join(c for c in folded if not unicodedata.combining(c))
    return " ".join(re.findall(r"\w+|[<>=]", letters))


def sections(path):
    result = {}
    heading = None
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("## "):
            heading = line[3:].strip()
            if not heading or heading in result:
                raise ValueError(f"{path.name}: section names must be nonempty and unique")
            result[heading] = []
        elif heading:
            result[heading].append(line.strip())
    return {name: " ".join(" ".join(lines).split()) for name, lines in result.items()}


def load_evidence(directory):
    documents = {p.name: sections(p) for p in sorted(directory.glob("*.md"))}
    if not documents:
        raise ValueError("At least one approved Markdown report is required")
    catalog = json.loads((directory / "questions.json").read_text(encoding="utf-8-sig"))
    if not isinstance(catalog, list):
        raise ValueError("The question catalog must be a list")
    index = defaultdict(set)
    for entry in catalog:
        if not isinstance(entry, dict) or any(
            not isinstance(entry.get(k), str) or not entry[k].strip()
            for k in ("document", "section", "quote")
        ):
            raise ValueError("Each catalog entry needs a document, section and quote")
        questions = entry.get("questions")
        if not isinstance(questions, list) or not questions or any(
            not isinstance(q, str) or not normalized(q) for q in questions
        ):
            raise ValueError("Each catalog entry needs reviewed questions")
        doc, section, quote = entry["document"], entry["section"], entry["quote"]
        passage = documents.get(doc, {}).get(section, "")
        if quote in passage:
            for question in questions:
                index[normalized(question)].add((doc, section, quote))
    return index


def answer_question(index, question):
    matches = index.get(normalized(question), set())
    if len(matches) != 1:
        return {"status": "insufficient_evidence", "answer": "Preuves insuffisantes.", "citations": []}
    document, section, quote = next(iter(matches))
    return {
        "status": "answered",
        "answer": quote,
        "citations": [{"document": document, "section": section}],
    }


def main():
    parser = argparse.ArgumentParser(description="Answer a reviewed question with a verifiable excerpt.")
    parser.add_argument("question")
    parser.add_argument("--reports", type=Path, default=DEFAULT_REPORTS)
    args = parser.parse_args()
    print(json.dumps(answer_question(load_evidence(args.reports), args.question), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
