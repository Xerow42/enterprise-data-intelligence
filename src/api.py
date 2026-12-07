"""Read-only local API for published Northstar batches."""

import json
import os
import re
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from urllib.parse import quote

import pyarrow.parquet as pq
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from src.report_qa import answer, passages


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=500)


def latest(warehouse):
    candidates = []
    for path in (warehouse / "batches").glob("*/manifest.json"):
        if re.fullmatch(r"[0-9a-f]{64}", path.parent.name):
            manifest = json.loads(path.read_text(encoding="utf-8"))
            if manifest["batch_id"] != path.parent.name:
                raise HTTPException(503, "Inconsistent batch manifest")
            candidates.append(
                (datetime.fromisoformat(manifest["ingested_at_utc"]), path, manifest)
            )
    if not candidates:
        raise HTTPException(503, "Publish a batch with python -m src.pipeline")
    _, path, manifest = max(candidates)
    return path.parent, manifest


def create_app(warehouse, frontend):
    app = FastAPI(title="Northstar Retail", version="1.0")
    warehouse = Path(warehouse)

    @app.get("/health")
    def health():
        _, manifest = latest(warehouse)
        return {
            k: manifest[k] for k in ("batch_id", "ingested_at_utc", "pipeline_version")
        }

    @app.get("/kpis")
    def kpis(
        month: str | None = Query(
            default=None, pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$"
        ),
    ):
        batch, manifest = latest(warehouse)
        try:
            filters = [("order_month", "=", date.fromisoformat(month + "-01"))] if month else None
        except ValueError as exc:
            raise HTTPException(422, "Invalid calendar month") from exc
        rows = pq.read_table(
            batch / "gold/monthly_sales.parquet", filters=filters
        ).to_pylist()
        return {
            "batch_id": batch.name,
            "ingested_at_utc": manifest["ingested_at_utc"],
            "months": [
                {
                    k: str(v) if isinstance(v, (Decimal, date)) else v
                    for k, v in row.items()
                }
                for row in sorted(rows, key=lambda r: r["order_month"])
            ],
        }

    @app.get("/reports/search")
    def search(q: str = Query(min_length=1, max_length=500)):
        batch, _manifest = latest(warehouse)
        return {
            "results": [
                {
                    "document": doc,
                    "section": section,
                    "text": body,
                    "url": f"/reports/{batch.name}/{quote(doc, safe='')}",
                }
                for doc, section, body in passages(batch / "bronze/reports", q)[:8]
            ]
        }

    @app.get("/reports/{batch_id}/{document}", response_class=PlainTextResponse)
    def report(batch_id: str, document: str):
        if re.fullmatch(r"[0-9a-f]{64}", batch_id):
            batch = warehouse / "batches" / batch_id
            if (batch / "manifest.json").is_file():
                for path in (batch / "bronze/reports").glob("*.md"):
                    if path.name == document:
                        return path.read_text(encoding="utf-8-sig")
        raise HTTPException(404, "Unknown report")

    @app.post("/chat")
    def chat(request: Question):
        batch, _manifest = latest(warehouse)
        reports = batch / "bronze/reports"
        result = answer(reports, request.question)
        for citation in result["citations"]:
            citation["url"] = f"/reports/{batch.name}/{quote(citation['document'], safe='')}"
        return result

    if (Path(frontend) / "index.html").is_file():
        app.mount("/", StaticFiles(directory=frontend, html=True), name="dashboard")
    return app


app = create_app(
    os.environ.get("NORTHSTAR_WAREHOUSE", "warehouse"),
    Path(__file__).resolve().parents[1] / "frontend/dist",
)
