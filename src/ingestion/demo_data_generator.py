"""Deterministic 5,000-record synthetic payment generator for offline demo fallback."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Literal

import numpy as np
from pydantic import BaseModel, Field

DEMO_RECORD_COUNT = 5000
DEFAULT_SEED = 2026

PAYMENT_METHODS = ["UPI", "Credit Card", "Debit Card", "Net Banking", "Wallet"]
PAYMENT_METHOD_WEIGHTS = [0.28, 0.32, 0.18, 0.10, 0.12]

PAYMENT_STATUSES = ["SUCCESS", "FAILED", "PENDING", "REFUNDED"]
PAYMENT_STATUS_WEIGHTS = [0.74, 0.12, 0.08, 0.06]

REGIONS = ["North America", "Europe", "Asia Pacific", "Latin America", "Middle East"]
CATEGORIES = ["Electronics", "Clothing", "Home", "Books", "Sports"]
CATEGORY_PRICE_RANGES = {
    "Electronics": (55.0, 1450.0),
    "Clothing": (18.0, 220.0),
    "Home": (25.0, 520.0),
    "Books": (10.0, 75.0),
    "Sports": (22.0, 440.0),
}

DEFAULT_FRONTEND_DEMO_PATH = (
    Path(__file__).resolve().parents[2] / "frontend" / "public" / "demo" / "payments_5000.json"
)


class DemoPaymentRecord(BaseModel):
    payment_id: str
    order_id: str
    customer_id: str
    product_id: str
    payment_method: Literal["UPI", "Credit Card", "Debit Card", "Net Banking", "Wallet"]
    amount: float = Field(gt=0)
    currency: str = "USD"
    payment_status: Literal["SUCCESS", "FAILED", "PENDING", "REFUNDED"]
    transaction_timestamp: str
    region: str
    product_category: str
    quantity: int = Field(ge=1)
    is_anomaly: bool


def generate_5000_demo_payments(seed: int = DEFAULT_SEED) -> list[dict[str, Any]]:
    """Generate exactly 5,000 deterministic, schema-validated synthetic payment records."""
    rng = np.random.default_rng(seed)
    ref_time = datetime(2026, 11, 1, 12, 0, 0, tzinfo=timezone.utc)

    methods = rng.choice(PAYMENT_METHODS, size=DEMO_RECORD_COUNT, p=PAYMENT_METHOD_WEIGHTS)
    statuses = rng.choice(PAYMENT_STATUSES, size=DEMO_RECORD_COUNT, p=PAYMENT_STATUS_WEIGHTS)
    regions = rng.choice(REGIONS, size=DEMO_RECORD_COUNT, p=[0.34, 0.25, 0.24, 0.10, 0.07])
    categories = rng.choice(CATEGORIES, size=DEMO_RECORD_COUNT)
    quantities = rng.integers(1, 5, size=DEMO_RECORD_COUNT)

    customer_nums = rng.integers(1, 801, size=DEMO_RECORD_COUNT)
    product_nums = rng.integers(1, 151, size=DEMO_RECORD_COUNT)
    days_ago = rng.integers(0, 90, size=DEMO_RECORD_COUNT)
    seconds_offset = rng.integers(0, 86400, size=DEMO_RECORD_COUNT)

    anomaly_flags = np.zeros(DEMO_RECORD_COUNT, dtype=bool)
    anomaly_indices = rng.choice(DEMO_RECORD_COUNT, size=125, replace=False)
    anomaly_flags[anomaly_indices] = True

    records: list[dict[str, Any]] = []
    for idx in range(DEMO_RECORD_COUNT):
        cat = str(categories[idx])
        low, high = CATEGORY_PRICE_RANGES[cat]
        unit_price = float(rng.uniform(low, high))
        qty = int(quantities[idx])
        amount = round(unit_price * qty, 2)
        if anomaly_flags[idx]:
            amount = round(amount * float(rng.uniform(3.5, 6.0)), 2)

        ts = ref_time - timedelta(days=int(days_ago[idx]), seconds=int(seconds_offset[idx]))
        rec = DemoPaymentRecord(
            payment_id=f"PAY-{idx + 1:05d}",
            order_id=f"ORD-{idx + 1:05d}",
            customer_id=f"CUST-{int(customer_nums[idx]):04d}",
            product_id=f"PROD-{int(product_nums[idx]):04d}",
            payment_method=str(methods[idx]),  # type: ignore[arg-type]
            amount=max(0.01, amount),
            currency="USD",
            payment_status=str(statuses[idx]),  # type: ignore[arg-type]
            transaction_timestamp=ts.isoformat(),
            region=str(regions[idx]),
            product_category=cat,
            quantity=qty,
            is_anomaly=bool(anomaly_flags[idx]),
        )
        records.append(rec.model_dump())

    return records


def compute_demo_aggregations(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute reconciled summary aggregations directly from the 5,000 records."""
    total = len(records)
    successful = sum(1 for r in records if r["payment_status"] == "SUCCESS")
    failed = sum(1 for r in records if r["payment_status"] == "FAILED")
    pending = sum(1 for r in records if r["payment_status"] == "PENDING")
    refunded = sum(1 for r in records if r["payment_status"] == "REFUNDED")
    total_amount = round(sum(float(r["amount"]) for r in records), 2)
    avg_amount = round(total_amount / total, 2) if total else 0.0
    success_rate = round((successful / total) * 100.0, 2) if total else 0.0

    return {
        "total_transactions": total,
        "successful_payments": successful,
        "failed_payments": failed,
        "pending_payments": pending,
        "refunded_payments": refunded,
        "total_transaction_value": total_amount,
        "average_transaction_value": avg_amount,
        "payment_success_rate": success_rate,
    }


def export_demo_json(output_path: Path | str = DEFAULT_FRONTEND_DEMO_PATH, seed: int = DEFAULT_SEED) -> Path:
    """Generate and write the 5,000-record synthetic dataset as JSON."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    records = generate_5000_demo_payments(seed=seed)
    out.write_text(json.dumps(records))
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate 5,000 synthetic demo payment records.")
    parser.add_argument("--output", default=str(DEFAULT_FRONTEND_DEMO_PATH))
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()

    target = export_demo_json(args.output, seed=args.seed)
    data = json.loads(target.read_text())
    agg = compute_demo_aggregations(data)
    print(f"Generated {len(data)} synthetic records -> {target}")
    print("Reconciled summary:", json.dumps(agg, indent=2))
