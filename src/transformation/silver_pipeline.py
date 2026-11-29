"""Silver layer transformation: Bronze -> cleaned, validated, deduplicated Silver Lakehouse."""

from __future__ import annotations

import argparse
from pathlib import Path

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql.functions import col, to_date, to_timestamp, trim, upper

from src.transformation.spark_session import (
    get_spark_session,
    merge_lakehouse_table,
    read_lakehouse_table,
)

DEFAULT_BRONZE_DIR = Path("spark/bronze")
DEFAULT_SILVER_DIR = Path("spark/silver")


def clean_customers(df: DataFrame) -> DataFrame:
    return (
        df.filter(col("customer_id").isNotNull() & col("email").isNotNull())
        .withColumn("first_name", trim(col("first_name")))
        .withColumn("last_name", trim(col("last_name")))
        .withColumn("email", trim(col("email")))
        .withColumn("segment", trim(col("segment")))
        .withColumn("created_at", to_timestamp(col("created_at")))
        .dropDuplicates(["customer_id"])
    )


def clean_products(df: DataFrame) -> DataFrame:
    return (
        df.filter(col("product_id").isNotNull() & (col("price") >= 0) & (col("stock_quantity") >= 0))
        .withColumn("product_name", trim(col("product_name")))
        .withColumn("category", trim(col("category")))
        .withColumn("created_at", to_timestamp(col("created_at")))
        .dropDuplicates(["product_id"])
    )


def clean_orders(df: DataFrame, valid_customers: DataFrame) -> DataFrame:
    cleaned = (
        df.filter(
            col("order_id").isNotNull()
            & col("customer_id").isNotNull()
            & (col("total_amount") >= 0)
        )
        .withColumn("status", upper(trim(col("status"))))
        .withColumn("order_date", to_timestamp(col("order_date")))
        .withColumn("order_day", to_date(col("order_date")))
        .dropDuplicates(["order_id"])
    )
    return cleaned.join(valid_customers.select("customer_id"), on="customer_id", how="left_semi")


def clean_order_items(
    df: DataFrame, valid_orders: DataFrame, valid_products: DataFrame
) -> DataFrame:
    cleaned = (
        df.filter(
            col("order_item_id").isNotNull()
            & (col("quantity") > 0)
            & (col("unit_price") >= 0)
        )
        .dropDuplicates(["order_item_id"])
    )
    return cleaned.join(valid_orders.select("order_id"), on="order_id", how="left_semi").join(
        valid_products.select("product_id"), on="product_id", how="left_semi"
    )


def clean_payments(df: DataFrame, valid_orders: DataFrame) -> DataFrame:
    cleaned = (
        df.filter(
            col("payment_id").isNotNull()
            & col("order_id").isNotNull()
            & col("payment_method").isNotNull()
            & (col("payment_amount") >= 0)
        )
        .withColumn("payment_method", upper(trim(col("payment_method"))))
        .withColumn("payment_status", upper(trim(col("payment_status"))))
        .withColumn("payment_timestamp", to_timestamp(col("payment_timestamp")))
        .withColumn("payment_day", to_date(col("payment_timestamp")))
        .dropDuplicates(["payment_id"])
    )
    return cleaned.join(valid_orders.select("order_id"), on="order_id", how="left_semi")


def clean_inventory(df: DataFrame, valid_products: DataFrame) -> DataFrame:
    cleaned = (
        df.filter(col("inventory_id").isNotNull() & (col("stock_on_hand") >= 0))
        .withColumn("warehouse_location", upper(trim(col("warehouse_location"))))
        .withColumn("last_restocked_at", to_timestamp(col("last_restocked_at")))
        .withColumn("updated_at", to_timestamp(col("updated_at")))
        .dropDuplicates(["inventory_id"])
    )
    return cleaned.join(valid_products.select("product_id"), on="product_id", how="left_semi")


def clean_reviews(
    df: DataFrame, valid_customers: DataFrame, valid_products: DataFrame
) -> DataFrame:
    cleaned = (
        df.filter(
            col("review_id").isNotNull() & (col("rating") >= 1) & (col("rating") <= 5)
        )
        .withColumn("review_timestamp", to_timestamp(col("review_timestamp")))
        .dropDuplicates(["review_id"])
    )
    return cleaned.join(valid_customers.select("customer_id"), on="customer_id", how="left_semi").join(
        valid_products.select("product_id"), on="product_id", how="left_semi"
    )


def clean_clickstream(df: DataFrame) -> DataFrame:
    return (
        df.filter(col("event_id").isNotNull() & col("session_id").isNotNull())
        .withColumn("event_type", trim(col("event_type")))
        .withColumn("device_type", trim(col("device_type")))
        .withColumn("event_timestamp", to_timestamp(col("event_timestamp")))
        .dropDuplicates(["event_id"])
    )


def run_silver_pipeline(
    bronze_dir: Path | str = DEFAULT_BRONZE_DIR,
    silver_dir: Path | str = DEFAULT_SILVER_DIR,
) -> dict[str, dict[str, str | int]]:
    """Transform Bronze tables into validated Silver Lakehouse tables."""
    b_dir = Path(bronze_dir)
    s_dir = Path(silver_dir)
    spark = get_spark_session("EcommerceSilverBatch")
    results: dict[str, dict[str, str | int]] = {}

    try:
        customers = clean_customers(read_lakehouse_table(spark, b_dir / "customers"))
        products = clean_products(read_lakehouse_table(spark, b_dir / "products"))
        orders = clean_orders(read_lakehouse_table(spark, b_dir / "orders"), customers)
        order_items = clean_order_items(
            read_lakehouse_table(spark, b_dir / "order_items"), orders, products
        )
        payments = clean_payments(read_lakehouse_table(spark, b_dir / "payments"), orders)
        inventory = clean_inventory(read_lakehouse_table(spark, b_dir / "inventory"), products)
        reviews = clean_reviews(read_lakehouse_table(spark, b_dir / "reviews"), customers, products)
        clickstream = clean_clickstream(read_lakehouse_table(spark, b_dir / "clickstream"))

        tables: list[tuple[str, DataFrame, str, list[str] | None]] = [
            ("customers", customers, "customer_id", None),
            ("products", products, "product_id", None),
            ("orders", orders, "order_id", ["order_day"]),
            ("order_items", order_items, "order_item_id", None),
            ("payments", payments, "payment_id", ["payment_day"]),
            ("inventory", inventory, "inventory_id", None),
            ("reviews", reviews, "review_id", None),
            ("clickstream", clickstream, "event_id", None),
        ]

        for name, df, pk, part_cols in tables:
            mode_used = merge_lakehouse_table(
                spark, df, s_dir / name, merge_key=pk, partition_by=part_cols
            )
            results[name] = {"rows": df.count(), "mode": mode_used}
    finally:
        spark.stop()

    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Silver transformation pipeline.")
    parser.add_argument("--bronze-dir", default=str(DEFAULT_BRONZE_DIR))
    parser.add_argument("--silver-dir", default=str(DEFAULT_SILVER_DIR))
    args = parser.parse_args()

    res = run_silver_pipeline(args.bronze_dir, args.silver_dir)
    for tbl, info in res.items():
        print(f"Silver [{tbl}]: {info['rows']} rows ({info['mode']})")
