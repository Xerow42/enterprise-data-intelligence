"""Export one small, synthetic retail batch as an editable Power BI Desktop project."""

import argparse
import hashlib
import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from src.retail_model import tables

SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/"
COLUMNS = {
    "Sales": {
        "order_id": "string",
        "order_date": "dateTime",
        "product_id": "string",
        "store_id": "string",
        "quantity": "int64",
        "gross_sales_eur": "decimal",
        "line_discount_eur": "decimal",
        "sales_before_refunds_eur": "decimal",
    },
    "Returns": {
        "return_id": "string",
        "return_date": "dateTime",
        "product_id": "string",
        "store_id": "string",
        "returned_qty": "int64",
    },
    "Inventory": {
        "date": "dateTime",
        "product_id": "string",
        "store_id": "string",
        "available_qty": "int64",
    },
    "Product": {"product_id": "string", "product_name": "string", "category": "string"},
    "Store": {"store_id": "string", "city": "string", "region": "string"},
    "Calendar": {"date": "dateTime"},
    "Publication": {"batch": "string", "published": "string", "rejected": "int64"},
}
MEASURES = {
    "Net sales EUR": "SUM(Sales[sales_before_refunds_eur])",
    "Gross sales EUR": "SUM(Sales[gross_sales_eur])",
    "Discounts EUR": "SUM(Sales[line_discount_eur])",
    "Orders": "DISTINCTCOUNT(Sales[order_id])",
    "Units sold": "SUM(Sales[quantity])",
    "Average basket EUR": "DIVIDE([Net sales EUR], [Orders])",
    "Returned units": "SUM(Returns[returned_qty])",
    "Return rate": "DIVIDE([Returned units], [Units sold])",
    "Stockout rate": "DIVIDE(COUNTROWS(FILTER(Inventory,Inventory[available_qty] = 0)), COUNTROWS(Inventory))",
    "Rejected rows": "SUM(Publication[rejected])",
}
PAGES = [
    ("Executive Overview", [("Sales", n) for n in list(MEASURES)[:6]]),
    (
        "Regional and Product Performance",
        [
            ("Store", "region"),
            ("Product", "category"),
            ("Sales", "Net sales EUR"),
            ("Sales", "Units sold"),
        ],
    ),
    (
        "Inventory and Returns",
        [
            ("Calendar", "date"),
            ("Sales", "Returned units"),
            ("Sales", "Return rate"),
            ("Sales", "Stockout rate"),
        ],
    ),
    (
        "Data Quality and Freshness",
        [
            ("Publication", "published"),
            ("Publication", "batch"),
            ("Sales", "Rejected rows"),
        ],
    ),
]


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def m_literal(v):
    if isinstance(v, date):
        return f"#datetime({v.year},{v.month},{v.day},0,0,0)"
    if isinstance(v, (int, Decimal)):
        return str(v)
    return (
        '"'
        + v.replace("#(", "#(#)(")
        .replace('"', '""')
        .replace("\n", "#(lf)")
        .replace("\r", "#(cr)")
        + '"'
    )


def model(data):
    result = []
    m_types = {
        "dateTime": "datetime",
        "string": "text",
        "decimal": "number",
        "int64": "number",
    }
    for name, fields in COLUMNS.items():
        columns = [
            {"name": f, "dataType": t, "sourceColumn": f, "summarizeBy": "none"}
            for f, t in fields.items()
        ]
        signature = ", ".join(f"{f}={m_types[t]}" for f, t in fields.items())
        rows = ",\n".join(
            "{" + ", ".join(m_literal(row[f]) for f in fields) + "}"
            for row in data[name]
        )
        expr = f"#table(type table [{signature}], {{{rows}}})"
        table = {
            "name": name,
            "columns": columns,
            "partitions": [
                {
                    "name": name,
                    "mode": "import",
                    "source": {"type": "m", "expression": expr},
                }
            ],
        }
        if name == "Sales":
            table["measures"] = [
                {
                    "name": n,
                    "expression": v,
                    "formatString": "€ #,0.00"
                    if n.endswith("EUR")
                    else "0.0%"
                    if n.endswith("rate")
                    else "#,0",
                }
                for n, v in MEASURES.items()
            ]
        result.append(table)
    relations = []
    for fact, field in [
        ("Sales", "order_date"),
        ("Returns", "return_date"),
        ("Inventory", "date"),
    ]:
        for dim, src, dest in [
            ("Calendar", field, "date"),
            ("Store", "store_id", "store_id"),
            ("Product", "product_id", "product_id"),
        ]:
            relations.append(
                {
                    "name": f"{fact}_{dim}",
                    "fromTable": fact,
                    "fromColumn": src,
                    "toTable": dim,
                    "toColumn": dest,
                }
            )
    return {
        "name": "Northstar",
        "compatibilityLevel": 1601,
        "model": {
            "culture": "en-US",
            "defaultPowerBIDataSourceVersion": "powerBI_V3",
            "tables": result,
            "relationships": relations,
        },
    }


def visual(folder, name, kind, fields, x, y, width, height, order):
    projections = []
    for entity, prop in fields:
        ref = {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}
        field = {"Measure" if prop in MEASURES else "Column": ref}
        projections.append(
            {"field": field, "queryRef": entity + "." + prop, "nativeQueryRef": prop}
        )
    schema = SCHEMA + "report/definition/visualContainer/2.1.0/schema.json"
    write(
        folder / "visuals" / name / "visual.json",
        {
            "$schema": schema,
            "name": name,
            "position": {
                "x": x,
                "y": y,
                "z": order,
                "width": width,
                "height": height,
                "tabOrder": order,
            },
            "visual": {
                "visualType": kind,
                "query": {"queryState": {"Values": {"projections": projections}}},
            },
        },
    )


def build(batch, dest):
    if dest.exists():
        raise FileExistsError(f"Choose a new destination: {dest}")
    data = tables(batch)
    if sum(map(len, data.values())) > 10000:
        raise ValueError("Embedded demo export supports up to 10,000 rows")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dest.parent) as tmp:
        root = Path(tmp) / "project"
        report = root / "Northstar.Report"
        semantic = root / "Northstar.SemanticModel"
        write(
            root / "Northstar.pbip",
            {
                "version": "1.0",
                "artifacts": [{"report": {"path": "Northstar.Report"}}],
                "settings": {"enableAutoRecovery": True},
            },
        )
        write(semantic / "definition.pbism", {"version": "1.0", "settings": {}})
        write(semantic / "model.bim", model(data))
        write(
            report / "definition.pbir",
            {
                "version": "4.0",
                "datasetReference": {"byPath": {"path": "../Northstar.SemanticModel"}},
            },
        )
        definition = report / "definition"
        write(
            definition / "version.json",
            {
                "$schema": SCHEMA
                + "report/definition/versionMetadata/1.0.0/schema.json",
                "version": "2.0.0",
            },
        )
        write(
            definition / "report.json",
            {
                "$schema": SCHEMA + "report/definition/report/2.0.0/schema.json",
                "themeCollection": {},
            },
        )
        names = []
        for i, (title, fields) in enumerate(PAGES):
            name = hashlib.sha256(title.encode()).hexdigest()[:20]
            names.append(name)
            folder = definition / "pages" / name
            write(
                folder / "page.json",
                {
                    "$schema": SCHEMA + "report/definition/page/2.0.0/schema.json",
                    "name": name,
                    "displayName": title,
                    "displayOption": "FitToPage",
                    "width": 1280,
                    "height": 720,
                },
            )
            start = 20
            if i < 3:
                for n, slicer in enumerate(
                    [("Calendar", "date"), ("Store", "region"), ("Product", "category")]
                ):
                    visual(
                        folder,
                        "filter" + str(n),
                        "slicer",
                        [slicer],
                        20 + n * 410,
                        20,
                        390,
                        125,
                        n,
                    )
                start = 170
            visual(
                folder, "details", "tableEx", fields, 20, start, 1240, 700 - start, 4
            )
        write(
            definition / "pages/pages.json",
            {
                "$schema": SCHEMA + "report/definition/pagesMetadata/1.0.0/schema.json",
                "pageOrder": names,
                "activePageName": names[0],
            },
        )
        root.rename(dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    build(args.batch, args.destination)
