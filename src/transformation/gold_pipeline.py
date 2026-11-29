"""Gold layer analytical aggregations: Silver -> 6 business-ready Gold tables."""

from __future__ import annotations

import argparse
from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql.functions import (
    avg,
    col,
    count,
    countDistinct,
    datediff,
    lit,
    max as spark_max,
    min as spark_min,
    round as spark_round,
    sum as spark_sum,
    to_date,
    when,
)

from src.transformation.spark_session import (
    get_spark_session,
    read_lakehouse_table,
    write_lakehouse_table,
)

DEFAULT_SILVER_DIR = Path("spark/silver")
DEFAULT_GOLD_DIR = Path("spark/gold")


def build_gold_tables(
    silver_dir: Path | str = DEFAULT_SILVER_DIR,
    gold_dir: Path | str = DEFAULT_GOLD_DIR,
) -> dict[str, dict[str, str | int]]:
    """Build all 6 Gold analytical tables from Silver Lakehouse tables."""
    s_dir = Path(silver_dir)
    g_dir = Path(gold_dir)
    spark = get_spark_session("EcommerceGoldBatch")
    results: dict[str, dict[str, str | int]] = {}

    try:
        customers = read_lakehouse_table(spark, s_dir / "customers")
        products = read_lakehouse_table(spark, s_dir / "products")
        orders = read_lakehouse_table(spark, s_dir / "orders")
        order_items = read_lakehouse_table(spark, s_dir / "order_items")
        payments = read_lakehouse_table(spark, s_dir / "payments")
        inventory = read_lakehouse_table(spark, s_dir / "inventory")
        reviews = read_lakehouse_table(spark, s_dir / "reviews")

        # 1. gold_sales_summary
        gold_sales_summary = (
            orders.groupBy("status")
            .agg(
                count("order_id").alias("total_orders"),
                countDistinct("customer_id").alias("unique_customers"),
                spark_round(spark_sum("total_amount"), 2).alias("total_revenue"),
                spark_round(avg("total_amount"), 2).alias("avg_order_value"),
            )
        )

        # 2. gold_customer_analytics
        max_order_date = orders.agg(spark_max("order_date")).collect()[0][0]
        ref_date_lit = lit(max_order_date)

        cust_orders = orders.groupBy("customer_id").agg(
            count("order_id").alias("total_orders"),
            spark_round(spark_sum("total_amount"), 2).alias("total_spending"),
            spark_round(avg("total_amount"), 2).alias("avg_order_value"),
            spark_min("order_date").alias("first_order_date"),
            spark_max("order_date").alias("last_order_date"),
            spark_sum(when(col("status") == "RETURNED", 1).otherwise(0)).alias("returned_orders"),
        )

        gold_customer_analytics = (
            customers.join(cust_orders, on="customer_id", how="left")
            .fillna(0, subset=["total_orders", "total_spending", "avg_order_value", "returned_orders"])
            .withColumn(
                "days_since_last_purchase",
                when(
                    col("last_order_date").isNotNull(),
                    datediff(ref_date_lit, col("last_order_date")),
                ).otherwise(lit(365)),
            )
            .withColumn(
                "customer_lifetime_days",
                when(
                    col("first_order_date").isNotNull(),
                    datediff(ref_date_lit, col("first_order_date")),
                ).otherwise(lit(0)),
            )
        )

        # 3. gold_product_performance
        prod_sales = order_items.groupBy("product_id").agg(
            spark_sum("quantity").alias("units_sold"),
            spark_round(spark_sum(col("quantity") * col("unit_price") - col("discount_amount")), 2).alias(
                "net_revenue"
            ),
            count("order_id").alias("order_count"),
        )
        prod_reviews = reviews.groupBy("product_id").agg(
            count("review_id").alias("review_count"),
            spark_round(avg("rating"), 2).alias("avg_rating"),
        )
        gold_product_performance = (
            products.join(prod_sales, on="product_id", how="left")
            .join(prod_reviews, on="product_id", how="left")
            .fillna(0, subset=["units_sold", "net_revenue", "order_count", "review_count"])
        )

        # 4. gold_payment_analytics
        gold_payment_analytics = (
            payments.groupBy("payment_method")
            .agg(
                count("payment_id").alias("total_payments"),
                spark_round(spark_sum("payment_amount"), 2).alias("total_payment_amount"),
                spark_sum(when(col("payment_status") == "SUCCESS", 1).otherwise(0)).alias(
                    "successful_payments"
                ),
                spark_sum(when(col("payment_status") == "FAILED", 1).otherwise(0)).alias(
                    "failed_payments"
                ),
                spark_sum(when(col("payment_status") == "PENDING", 1).otherwise(0)).alias(
                    "pending_payments"
                ),
            )
            .withColumn(
                "success_rate_percentage",
                spark_round((col("successful_payments") / col("total_payments")) * 100.0, 2),
            )
        )

        # 5. gold_inventory_analytics
        gold_inventory_analytics = (
            inventory.join(
                products.select("product_id", "product_name", "category", "price", "cost_price"),
                on="product_id",
                how="left",
            )
            .withColumn(
                "needs_reorder",
                when(col("stock_on_hand") <= col("reorder_level"), lit(True)).otherwise(lit(False)),
            )
            .withColumn("stock_value", spark_round(col("stock_on_hand") * col("cost_price"), 2))
        )

        # 6. gold_daily_revenue
        gold_daily_revenue = (
            orders.withColumn("order_date_day", to_date(col("order_date")))
            .groupBy("order_date_day")
            .agg(
                count("order_id").alias("total_orders"),
                spark_sum(when(col("status") == "COMPLETED", 1).otherwise(0)).alias(
                    "completed_orders"
                ),
                spark_round(spark_sum("total_amount"), 2).alias("total_revenue"),
                spark_round(avg("total_amount"), 2).alias("avg_order_value"),
                countDistinct("customer_id").alias("unique_customers"),
            )
            .orderBy("order_date_day")
        )

        gold_tables = {
            "gold_sales_summary": gold_sales_summary,
            "gold_customer_analytics": gold_customer_analytics,
            "gold_product_performance": gold_product_performance,
            "gold_payment_analytics": gold_payment_analytics,
            "gold_inventory_analytics": gold_inventory_analytics,
            "gold_daily_revenue": gold_daily_revenue,
        }

        for name, df in gold_tables.items():
            fmt = write_lakehouse_table(df, g_dir / name, mode="overwrite")
            results[name] = {"rows": df.count(), "format": fmt}
    finally:
        spark.stop()

    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build 6 Gold analytical tables.")
    parser.add_argument("--silver-dir", default=str(DEFAULT_SILVER_DIR))
    parser.add_argument("--gold-dir", default=str(DEFAULT_GOLD_DIR))
    args = parser.parse_args()

    res = build_gold_tables(args.silver_dir, args.gold_dir)
    for tbl, info in res.items():
        print(f"Gold [{tbl}]: {info['rows']} rows ({info['format']})")
