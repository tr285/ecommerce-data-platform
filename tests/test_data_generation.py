"""Unit tests for data generation and relational integrity."""

from pathlib import Path
import pandas as pd

from src.ingestion.data_generator import generate_all_datasets


EXPECTED_FILES = [
    "customers.csv",
    "products.csv",
    "orders.csv",
    "order_items.csv",
    "payments.csv",
    "inventory.csv",
    "reviews.csv",
    "clickstream.csv",
]


def test_generate_all_datasets_reproducible(tmp_path: Path) -> None:
    dir_a = tmp_path / "run_a"
    dir_b = tmp_path / "run_b"

    counts_a = generate_all_datasets(n_orders=1000, output_dir=dir_a, seed=123)
    counts_b = generate_all_datasets(n_orders=1000, output_dir=dir_b, seed=123)

    assert counts_a == counts_b
    for fname in EXPECTED_FILES:
        assert (dir_a / fname).exists()

    orders_a = pd.read_csv(dir_a / "orders.csv")
    orders_b = pd.read_csv(dir_b / "orders.csv")
    pd.testing.assert_frame_equal(orders_a, orders_b)


def test_referential_integrity(tmp_path: Path) -> None:
    generate_all_datasets(n_orders=1000, output_dir=tmp_path, seed=42)

    customers = pd.read_csv(tmp_path / "customers.csv")
    products = pd.read_csv(tmp_path / "products.csv")
    orders = pd.read_csv(tmp_path / "orders.csv")
    order_items = pd.read_csv(tmp_path / "order_items.csv")
    payments = pd.read_csv(tmp_path / "payments.csv")
    inventory = pd.read_csv(tmp_path / "inventory.csv")
    reviews = pd.read_csv(tmp_path / "reviews.csv")
    clickstream = pd.read_csv(tmp_path / "clickstream.csv")

    assert orders["customer_id"].isin(customers["customer_id"]).all()
    assert order_items["order_id"].isin(orders["order_id"]).all()
    assert order_items["product_id"].isin(products["product_id"]).all()
    assert payments["order_id"].isin(orders["order_id"]).all()
    assert inventory["product_id"].isin(products["product_id"]).all()
    assert reviews["customer_id"].isin(customers["customer_id"]).all()
    assert reviews["product_id"].isin(products["product_id"]).all()
    assert clickstream["customer_id"].isin(customers["customer_id"]).all()


def test_error_injection(tmp_path: Path) -> None:
    generate_all_datasets(n_orders=500, output_dir=tmp_path, seed=42, error_rate=0.05)
    payments = pd.read_csv(tmp_path / "payments.csv")
    assert payments["payment_method"].isna().any() or (payments["payment_amount"] < 0).any()
    assert payments["payment_id"].duplicated().any()
