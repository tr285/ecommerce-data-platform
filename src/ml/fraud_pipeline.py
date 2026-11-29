"""Model 2: Payment Fraud & Anomaly Detection Pipeline."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor
from sklearn.preprocessing import StandardScaler

from src.mlops.registry import compute_dataset_version, log_and_register_model

FRAUD_FEATURES = [
    "payment_amount",
    "amount_to_customer_avg_ratio",
    "tx_count_customer",
    "time_since_prev_tx_min",
    "is_failed_or_pending",
    "method_code",
]

METHOD_CODE_MAP = {
    "CREDIT_CARD": 0,
    "DEBIT_CARD": 1,
    "UPI": 2,
    "NET_BANKING": 3,
    "WALLET": 4,
}


def build_fraud_features(payments_df: pd.DataFrame, orders_df: pd.DataFrame) -> pd.DataFrame:
    """Engineer transaction-level behavioral features for anomaly detection."""
    df = payments_df.merge(
        orders_df[["order_id", "customer_id", "total_amount"]],
        on="order_id",
        how="left",
    ).copy()
    df["payment_timestamp"] = pd.to_datetime(df["payment_timestamp"])
    df = df.sort_values(["customer_id", "payment_timestamp"]).reset_index(drop=True)

    cust_avg = df.groupby("customer_id")["payment_amount"].transform("mean").replace(0, 1.0)
    df["amount_to_customer_avg_ratio"] = df["payment_amount"] / cust_avg
    df["tx_count_customer"] = df.groupby("customer_id")["payment_id"].transform("count")

    prev_ts = df.groupby("customer_id")["payment_timestamp"].shift(1)
    df["time_since_prev_tx_min"] = (
        (df["payment_timestamp"] - prev_ts).dt.total_seconds().div(60.0).fillna(1440.0)
    )
    df["is_failed_or_pending"] = df["payment_status"].isin(["FAILED", "PENDING"]).astype(float)
    df["method_code"] = df["payment_method"].map(METHOD_CODE_MAP).fillna(0).astype(float)
    return df


def train_fraud_models(
    data_dir: Path | str = "data/raw",
    models_dir: Path | str = "models",
    contamination: float = 0.03,
    seed: int = 42,
) -> dict[str, Any]:
    """Train Isolation Forest and LOF anomaly detectors (unsupervised)."""
    d_dir = Path(data_dir)
    m_dir = Path(models_dir)
    m_dir.mkdir(parents=True, exist_ok=True)

    payments = pd.read_csv(d_dir / "payments.csv")
    orders = pd.read_csv(d_dir / "orders.csv")
    dataset_version = compute_dataset_version([d_dir / "payments.csv", d_dir / "orders.csv"])

    feat_df = build_fraud_features(payments, orders)
    X = feat_df[FRAUD_FEATURES].fillna(0.0).to_numpy(dtype=float)

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    iso_forest = IsolationForest(
        n_estimators=100, contamination=contamination, random_state=seed, n_jobs=-1
    )
    iso_preds = iso_forest.fit_predict(X_scaled)
    # Normalize decision_function to [0, 1] anomaly score (higher = more anomalous)
    raw_scores = -iso_forest.decision_function(X_scaled)
    min_s, max_s = float(raw_scores.min()), float(raw_scores.max())
    norm_scores = (raw_scores - min_s) / max(max_s - min_s, 1e-9)

    lof = LocalOutlierFactor(n_neighbors=20, contamination=contamination)
    lof_preds = lof.fit_predict(X_scaled)

    iso_flagged = int((iso_preds == -1).sum())
    lof_flagged = int((lof_preds == -1).sum())
    overlap = int(((iso_preds == -1) & (lof_preds == -1)).sum())

    metrics = {
        "anomaly_rate_isolation_forest": round(iso_flagged / max(len(X), 1), 4),
        "anomaly_rate_lof": round(lof_flagged / max(len(X), 1), 4),
        "consensus_overlap_count": float(overlap),
        "mean_anomaly_score": round(float(norm_scores.mean()), 4),
    }

    bundle = {
        "model": iso_forest,
        "scaler": scaler,
        "features": FRAUD_FEATURES,
        "score_min": min_s,
        "score_max": max_s,
        "threshold": 0.65,
    }
    reg_entry = log_and_register_model(
        model_name="fraud_model",
        model_obj=bundle,
        params={"algorithm": "IsolationForest", "contamination": contamination},
        metrics=metrics,
        primary_metric="mean_anomaly_score",
        higher_is_better=False,
        feature_names=FRAUD_FEATURES,
        dataset_version=dataset_version,
        models_dir=m_dir,
    )

    report = {
        "mode": "unsupervised_anomaly_detection",
        "note": "Ground-truth confirmed fraud labels are absent in raw payments; scores represent statistical transaction anomalies.",
        "total_transactions": len(X),
        "isolation_forest_flagged": iso_flagged,
        "lof_flagged": lof_flagged,
        "consensus_flagged": overlap,
        "metrics": metrics,
        "registry_version": reg_entry["version"],
    }
    (m_dir / "fraud_metrics.json").write_text(json.dumps(report, indent=2))
    return report


def score_payment_anomaly(
    tx: dict[str, Any], models_dir: Path | str = "models"
) -> dict[str, Any]:
    """Score a single payment transaction for anomaly risk."""
    import joblib

    bundle = joblib.load(Path(models_dir) / "fraud_model.joblib")
    scaler = bundle["scaler"]
    model = bundle["model"]

    method_code = float(METHOD_CODE_MAP.get(str(tx.get("payment_method", "CREDIT_CARD")).upper(), 0))
    is_failed = 1.0 if str(tx.get("payment_status", "SUCCESS")).upper() in {"FAILED", "PENDING"} else 0.0
    vec = np.array(
        [
            [
                float(tx.get("payment_amount", 0.0)),
                float(tx.get("amount_to_customer_avg_ratio", 1.0)),
                float(tx.get("tx_count_customer", 1.0)),
                float(tx.get("time_since_prev_tx_min", 1440.0)),
                is_failed,
                method_code,
            ]
        ]
    )
    vec_scaled = scaler.transform(vec)
    raw = float(-model.decision_function(vec_scaled)[0])
    score = (raw - bundle["score_min"]) / max(bundle["score_max"] - bundle["score_min"], 1e-9)
    score = float(np.clip(score, 0.0, 1.0))

    risk = "HIGH" if score >= bundle["threshold"] else "MEDIUM" if score >= 0.45 else "LOW"
    return {
        "anomaly_score": round(score, 4),
        "risk_classification": risk,
        "is_anomalous": score >= bundle["threshold"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train Payment Anomaly Detection models.")
    parser.add_argument("--data-dir", default="data/raw")
    parser.add_argument("--models-dir", default="models")
    args = parser.parse_args()
    res = train_fraud_models(args.data_dir, args.models_dir)
    print("Fraud/Anomaly detection complete:", json.dumps(res["metrics"], indent=2))
