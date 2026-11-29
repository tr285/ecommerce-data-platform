"""End-to-end Spark Bronze -> Silver -> Gold Lakehouse test."""

from pathlib import Path

import pytest

from src.ingestion.data_generator import generate_all_datasets
from src.transformation.bronze_pipeline import run_bronze_pipeline
from src.transformation.gold_pipeline import build_gold_tables
from src.transformation.silver_pipeline import run_silver_pipeline


def test_spark_bronze_silver_gold_pipeline(tmp_path: Path) -> None:
    raw_dir = tmp_path / "raw"
    bronze_dir = tmp_path / "bronze"
    silver_dir = tmp_path / "silver"
    gold_dir = tmp_path / "gold"

    generate_all_datasets(n_orders=300, output_dir=raw_dir, seed=42)

    bronze_res = run_bronze_pipeline(raw_dir=raw_dir, bronze_dir=bronze_dir)
    assert len(bronze_res) == 8

    silver_res = run_silver_pipeline(bronze_dir=bronze_dir, silver_dir=silver_dir)
    assert len(silver_res) == 8
    assert silver_res["orders"]["rows"] == 300

    gold_res = build_gold_tables(silver_dir=silver_dir, gold_dir=gold_dir)
    expected_gold = {
        "gold_sales_summary",
        "gold_customer_analytics",
        "gold_product_performance",
        "gold_payment_analytics",
        "gold_inventory_analytics",
        "gold_daily_revenue",
    }
    assert set(gold_res.keys()) == expected_gold
    for tbl in expected_gold:
        assert gold_res[tbl]["rows"] > 0
