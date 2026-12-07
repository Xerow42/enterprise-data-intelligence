"""Construct the portable Power BI demo model from a single published batch."""

import argparse
import csv
import json
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import pyarrow.parquet as pq


def csv_rows(directory, name):
    with (directory / (name + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def keyed(rows, keys):
    index = {}
    for row in rows:
        key = tuple(row[k] for k in keys)
        if not all(key) or key in index:
            raise ValueError(f"Empty or duplicate key {key}")
        index[key] = row
    return index


def tables(batch):
    retail = batch / "bronze/retail"
    products = csv_rows(retail, "products")
    stores = csv_rows(retail, "stores")
    product_ids = keyed(products, ["product_id"])
    store_ids = keyed(stores, ["store_id"])
    assignments = keyed(csv_rows(retail, "order_stores"), ["order_id"])
    sales = pq.read_table(batch / "silver/sales_lines.parquet").to_pylist()
    for row in sales:
        assignment = assignments.get((row["order_id"],))
        if assignment is None:
            raise ValueError(f"Missing store assignment for {row['order_id']}")
        row["store_id"] = assignment["store_id"]
        if (row["store_id"],) not in store_ids or (
            row["product_id"],
        ) not in product_ids:
            raise ValueError("Unknown dimension in sales")
    by_line = keyed(sales, ["order_id", "line_number"])
    returns = csv_rows(retail, "returns")
    keyed(returns, ["return_id"])
    returned = Counter()
    for row in returns:
        key = row["order_id"], int(row["line_number"])
        if key not in by_line:
            raise ValueError(f"Return refers to an unknown sale line: {key}")
        sale = by_line[key]
        qty = int(row["returned_qty"])
        returned[key] += qty
        if qty <= 0 or returned[key] > sale["quantity"]:
            raise ValueError("Return quantity outside sold quantity")
        when = date.fromisoformat(row["return_date"])
        if when < sale["order_date"]:
            raise ValueError("Return before sale")
        row.update(
            returned_qty=qty,
            return_date=when,
            product_id=sale["product_id"],
            store_id=sale["store_id"],
        )
    inventory = csv_rows(retail, "inventory")
    keyed(inventory, ["date", "store_id", "product_id"])
    for row in inventory:
        row.update(
            date=date.fromisoformat(row["date"]),
            available_qty=int(row["available_qty"]),
        )
        if (
            row["available_qty"] < 0
            or (row["store_id"],) not in store_ids
            or (row["product_id"],) not in product_ids
        ):
            raise ValueError("Invalid stock observation")
    dates = (
        [r["order_date"] for r in sales]
        + [r["return_date"] for r in returns]
        + [r["date"] for r in inventory]
    )
    calendar = []
    if dates:
        first = min(dates)
        calendar = [
            {"date": first + timedelta(days=i)}
            for i in range((max(dates) - first).days + 1)
        ]
    m = json.loads((batch / "manifest.json").read_text(encoding="utf-8"))
    rejects = sum(
        t["rows"] for name, t in m["tables"].items() if name.startswith("quality/")
    )
    return {
        "Sales": sales,
        "Returns": returns,
        "Inventory": inventory,
        "Product": products,
        "Store": stores,
        "Calendar": calendar,
        "Publication": [
            {
                "batch": m["batch_id"],
                "published": m["ingested_at_utc"],
                "rejected": rejects,
            }
        ],
    }


COLUMNS = {
    "Sales": ("order_id", "line_number", "order_date", "product_id", "store_id", "quantity",
              "unit_price_eur", "gross_sales_eur", "line_discount_eur", "sales_before_refunds_eur"),
    "Returns": ("return_id", "order_id", "line_number", "return_date", "product_id", "store_id", "returned_qty"),
    "Inventory": ("date", "product_id", "store_id", "available_qty"),
    "Product": ("product_id", "product_name", "category"),
    "Store": ("store_id", "city", "region"),
    "Calendar": ("date",),
    "Publication": ("batch", "published", "rejected"),
}


def export(batch, destination):
    destination = Path(destination)
    if destination.exists():
        raise FileExistsError(destination)
    data = tables(Path(batch))
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as temp:
        staging = Path(temp) / "tables"
        staging.mkdir()
        for name, columns in COLUMNS.items():
            with (staging / f"{name}.csv").open("w", encoding="utf-8-sig", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore")
                writer.writeheader()
                writer.writerows(data[name])
        staging.rename(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    export(args.batch, args.destination)
