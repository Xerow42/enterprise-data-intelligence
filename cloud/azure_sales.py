"""Curate a retail snapshot in Spark, using a private Azure volume on Databricks."""

import argparse
from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql import functions as F

from src.etl.monthly_sales import accepted_lines, classify_sales, monthly_totals


def run(spark, source, destination):
    orders, items = classify_sales(spark, Path(source))
    if (
        orders.where(F.col("reason").isNotNull()).limit(1).count()
        or items.where(F.col("reason").isNotNull()).limit(1).count()
    ):
        raise ValueError(
            "Input failed sales validation; curated publication was stopped"
        )
    monthly = monthly_totals(accepted_lines(items))
    monthly.write.mode("errorifexists").parquet(destination)
    return spark.read.parquet(destination).orderBy("order_month").collect()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "source",
        help="Directory with the two sales CSVs, e.g. /Volumes/catalog/schema/raw/batch",
    )
    parser.add_argument(
        "destination",
        help="Unused private curated directory on the Azure-backed volume",
    )
    args = parser.parse_args()
    spark = SparkSession.builder.appName("NorthstarAzureSales").getOrCreate()
    for row in run(spark, args.source, args.destination):
        print(row.asDict())
