from pyspark.sql import SparkSession, functions as F


def build_sales_tables(spark):
    orders = spark.read.csv(
        "data/sample/orders.csv",
        header=True,
        schema="order_id STRING, order_date DATE",
    )
    items = spark.read.csv(
        "data/sample/order_items.csv",
        header=True,
        schema=(
            "order_id STRING, line_number INT, product_id STRING, quantity INT, "
            "unit_price_eur DECIMAL(12,2), line_discount_eur DECIMAL(12,2)"
        ),
    )

    dated_items = items.join(orders, on="order_id", how="left")
    sales_lines = dated_items.withColumn(
        "sales_before_refunds_eur",
        F.col("quantity") * F.col("unit_price_eur") - F.col("line_discount_eur"),
    )

    monthly_sales = (
        sales_lines.withColumn("order_month", F.trunc("order_date", "month"))
        .groupBy("order_month")
        .agg(F.sum("sales_before_refunds_eur").alias("net_sales_before_refunds_eur"))
        .orderBy("order_month")
    )
    return sales_lines, monthly_sales


def main():
    spark = SparkSession.builder.master("local[2]").appName("MonthlySales").getOrCreate()
    try:
        sales_lines, monthly_sales = build_sales_tables(spark)
        sales_lines.select(
            "order_id", "line_number", "order_date", "sales_before_refunds_eur"
        ).orderBy("order_id", "line_number").show()
        monthly_sales.show(truncate=False)
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
