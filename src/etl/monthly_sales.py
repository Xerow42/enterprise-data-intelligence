from pathlib import Path

from pyspark.sql import SparkSession, Window, functions as F


SAMPLE = Path(__file__).resolve().parents[2] / "data" / "sample"
ORDER_FIELDS = ("order_id", "order_date")
ITEM_FIELDS = (
    "order_id", "line_number", "product_id", "quantity",
    "unit_price_eur", "line_discount_eur",
)


def read_source(spark, path, fields):
    frame = spark.read.options(header=True, mode="FAILFAST", escape='"', multiLine=True).csv(str(path))
    if tuple(frame.columns) != fields:
        raise ValueError(f"{path.name}: expected header {','.join(fields)}")
    raw = F.to_json(F.struct(*fields), options={"ignoreNullFields": "false"})
    return frame.select(raw.alias("raw_record"), *[F.trim(F.col(c)).alias(c) for c in fields])


def positive_integer(name):
    value = F.col(name)
    return F.when(value.rlike(r"^[0-9]+$"), value.try_cast("int"))


def euro_amount(name):
    value = F.col(name)
    return F.when(value.rlike(r"^-?[0-9]+(\.[0-9]{1,2})?$"), value.try_cast("decimal(12,2)"))


def annotate_orders(raw):
    order_date = F.col("order_date")
    orders = raw.withColumn(
        "order_date",
        F.when(
            order_date.rlike(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$") & ~order_date.startswith("0000-"),
            order_date.try_cast("date"),
        ),
    )
    duplicate = F.count("*").over(Window.partitionBy("order_id")) > 1
    return orders.withColumn(
        "reason",
        F.when(F.coalesce(F.col("order_id"), F.lit("")) == "", "missing_order_id")
        .when(duplicate, "duplicate_order_id")
        .when(F.col("order_date").isNull(), "invalid_order_date"),
    )


def annotate_items(raw, orders):
    items = raw.withColumns({
        "line_number": positive_integer("line_number"),
        "quantity": positive_integer("quantity"),
        "unit_price_eur": euro_amount("unit_price_eur"),
        "line_discount_eur": euro_amount("line_discount_eur"),
    })
    duplicate = F.count("*").over(Window.partitionBy("order_id", "line_number")) > 1
    gross = F.col("quantity") * F.col("unit_price_eur")
    items = items.withColumn("duplicate_line", duplicate).join(orders, "order_id", "left")
    price = F.col("unit_price_eur")
    discount = F.col("line_discount_eur")
    return items.withColumn(
        "reason",
        F.when(F.coalesce(F.col("order_id"), F.lit("")) == "", "missing_order_id")
        .when(F.col("line_number").isNull() | (F.col("line_number") < 1), "invalid_line_number")
        .when(F.col("duplicate_line"), "duplicate_line_key")
        .when(F.coalesce(F.col("product_id"), F.lit("")) == "", "missing_product_id")
        .when(F.col("quantity").isNull() | (F.col("quantity") < 1), "invalid_quantity")
        .when(price.isNull() | (price < 0), "invalid_unit_price")
        .when(discount.isNull() | (discount < 0) | (discount > gross), "invalid_discount")
        .when(F.col("order_date").isNull(), "unknown_order_id"),
    ).drop("duplicate_line")


def classify_sales(spark, source):
    orders = annotate_orders(read_source(spark, source / "orders.csv", ORDER_FIELDS))
    valid_orders = orders.filter(F.col("reason").isNull()).select(*ORDER_FIELDS)
    items = annotate_items(read_source(spark, source / "order_items.csv", ITEM_FIELDS), valid_orders)
    return orders, items


def accepted_lines(items):
    return (
        items.filter(F.col("reason").isNull())
        .select(*ITEM_FIELDS, "order_date")
        .withColumn("gross_sales_eur", F.col("quantity") * F.col("unit_price_eur"))
        .withColumn("sales_before_refunds_eur", F.col("gross_sales_eur") - F.col("line_discount_eur"))
    )


def monthly_totals(lines):
    return (
        lines.withColumn("order_month", F.trunc("order_date", "month"))
        .groupBy("order_month")
        .agg(
            F.sum("sales_before_refunds_eur").alias("net_sales_before_refunds_eur"),
            F.sum("gross_sales_eur").alias("gross_sales_eur"),
            F.sum("line_discount_eur").alias("discounts_eur"),
            F.countDistinct("order_id").alias("orders_with_sales"),
            F.sum("quantity").alias("units_sold"),
        )
        .orderBy("order_month")
    )


def build_sales_tables(spark):
    _, items = classify_sales(spark, SAMPLE)
    lines = accepted_lines(items)
    monthly = monthly_totals(lines).select("order_month", "net_sales_before_refunds_eur")
    return lines.select(*ITEM_FIELDS, "order_date", "sales_before_refunds_eur"), monthly


def main():
    spark = SparkSession.builder.master("local[2]").appName("MonthlySales").getOrCreate()
    try:
        lines, monthly = build_sales_tables(spark)
        lines.select("order_id", "line_number", "order_date", "sales_before_refunds_eur").orderBy(
            "order_id", "line_number"
        ).show()
        monthly.show(truncate=False)
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
