import unittest
from datetime import date
from decimal import Decimal

from pyspark.sql import SparkSession
from src.etl.monthly_sales import build_sales_tables


class MonthlySalesTest(unittest.TestCase):
    def test_monthly_totals_from_sample_orders(self):
        spark = SparkSession.builder.master("local[2]").appName("MonthlySalesTest").getOrCreate()
        self.addCleanup(spark.stop)

        _, monthly_sales = build_sales_tables(spark)
        actual = [
            (row.order_month, row.net_sales_before_refunds_eur)
            for row in monthly_sales.collect()
        ]
        expected = [
            (date(2026, 1, 1), Decimal("50.00")),
            (date(2026, 2, 1), Decimal("30.00")),
        ]
        self.assertEqual(actual, expected)