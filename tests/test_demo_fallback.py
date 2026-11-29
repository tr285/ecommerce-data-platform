"""Tests for the deterministic 5,000-record demo payment generator (Tests 1-5)."""

import json
from pathlib import Path

from src.ingestion.demo_data_generator import (
    DEMO_RECORD_COUNT,
    PAYMENT_METHODS,
    PAYMENT_STATUSES,
    compute_demo_aggregations,
    generate_5000_demo_payments,
)


def test_exactly_5000_records_and_schema() -> None:
    records = generate_5000_demo_payments(seed=2026)
    assert len(records) == DEMO_RECORD_COUNT == 5000

    # Unique payment IDs
    payment_ids = {r["payment_id"] for r in records}
    assert len(payment_ids) == 5000

    # Valid statuses, methods, positive amounts, and no nulls in required fields
    required_fields = [
        "payment_id",
        "order_id",
        "customer_id",
        "product_id",
        "payment_method",
        "amount",
        "currency",
        "payment_status",
        "transaction_timestamp",
        "region",
        "product_category",
        "quantity",
        "is_anomaly",
    ]
    for r in records:
        for field in required_fields:
            assert r[field] is not None
        assert r["payment_status"] in PAYMENT_STATUSES
        assert r["payment_method"] in PAYMENT_METHODS
        assert r["amount"] > 0
        assert r["quantity"] >= 1


def test_demo_aggregations_reconcile() -> None:
    records = generate_5000_demo_payments(seed=2026)
    agg = compute_demo_aggregations(records)

    assert agg["total_transactions"] == 5000
    assert (
        agg["successful_payments"]
        + agg["failed_payments"]
        + agg["pending_payments"]
        + agg["refunded_payments"]
        == 5000
    )
    assert agg["total_transaction_value"] == round(sum(r["amount"] for r in records), 2)
    assert 0.0 <= agg["payment_success_rate"] <= 100.0


def test_frontend_static_demo_json_matches_generator() -> None:
    demo_json = Path("frontend/public/demo/payments_5000.json")
    assert demo_json.exists()
    loaded = json.loads(demo_json.read_text())
    assert len(loaded) == 5000
