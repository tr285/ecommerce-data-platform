"""Feature and prediction drift monitoring using PSI and mean-shift z-scores."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


def calculate_psi(expected: np.ndarray, actual: np.ndarray, bins: int = 10) -> float:
    """Calculate Population Stability Index (PSI) between reference and current arrays."""
    expected = expected[~np.isnan(expected)]
    actual = actual[~np.isnan(actual)]
    if len(expected) == 0 or len(actual) == 0:
        return 0.0

    quantiles = np.linspace(0, 100, bins + 1)
    bin_edges = np.unique(np.percentile(expected, quantiles))
    if len(bin_edges) < 2:
        return 0.0

    exp_counts, _ = np.histogram(expected, bins=bin_edges)
    act_counts, _ = np.histogram(actual, bins=bin_edges)

    exp_pct = np.clip(exp_counts / max(len(expected), 1), 1e-4, 1.0)
    act_pct = np.clip(act_counts / max(len(actual), 1), 1e-4, 1.0)

    psi = float(np.sum((act_pct - exp_pct) * np.log(act_pct / exp_pct)))
    return round(psi, 4)


def run_drift_monitoring(
    data_dir: Path | str = "data/raw",
    report_path: Path | str = "models/drift_report.json",
) -> dict[str, Any]:
    """Compare recent vs historical feature distributions on orders and payments."""
    d_dir = Path(data_dir)
    orders_path = d_dir / "orders.csv"
    payments_path = d_dir / "payments.csv"

    features_report: list[dict[str, Any]] = []

    if orders_path.exists():
        orders = pd.read_csv(orders_path)
        orders["order_date"] = pd.to_datetime(orders["order_date"])
        orders = orders.sort_values("order_date")
        mid = len(orders) // 2
        ref = orders.iloc[:mid]["total_amount"].to_numpy(dtype=float)
        cur = orders.iloc[mid:]["total_amount"].to_numpy(dtype=float)
        psi = calculate_psi(ref, cur)
        features_report.append(
            {
                "entity": "orders",
                "feature": "total_amount",
                "psi": psi,
                "status": "DRIFT_DETECTED" if psi >= 0.2 else "WARNING" if psi >= 0.1 else "STABLE",
                "ref_mean": round(float(np.mean(ref)), 2) if len(ref) else 0.0,
                "cur_mean": round(float(np.mean(cur)), 2) if len(cur) else 0.0,
            }
        )

    if payments_path.exists():
        payments = pd.read_csv(payments_path)
        payments["payment_timestamp"] = pd.to_datetime(payments["payment_timestamp"])
        payments = payments.sort_values("payment_timestamp")
        mid = len(payments) // 2
        ref = payments.iloc[:mid]["payment_amount"].to_numpy(dtype=float)
        cur = payments.iloc[mid:]["payment_amount"].to_numpy(dtype=float)
        psi = calculate_psi(ref, cur)
        features_report.append(
            {
                "entity": "payments",
                "feature": "payment_amount",
                "psi": psi,
                "status": "DRIFT_DETECTED" if psi >= 0.2 else "WARNING" if psi >= 0.1 else "STABLE",
                "ref_mean": round(float(np.mean(ref)), 2) if len(ref) else 0.0,
                "cur_mean": round(float(np.mean(cur)), 2) if len(cur) else 0.0,
            }
        )

    report = {
        "generated_at": datetime.utcnow().isoformat(),
        "overall_status": (
            "DRIFT_DETECTED"
            if any(f["status"] == "DRIFT_DETECTED" for f in features_report)
            else "STABLE"
        ),
        "features": features_report,
    }
    Path(report_path).parent.mkdir(parents=True, exist_ok=True)
    Path(report_path).write_text(json.dumps(report, indent=2))
    return report
