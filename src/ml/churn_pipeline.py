"""Model 1: Customer Churn Prediction Pipeline (leak-free temporal split)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import GridSearchCV, StratifiedKFold, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from src.mlops.registry import compute_dataset_version, log_and_register_model

CHURN_FEATURES = [
    "purchase_frequency",
    "avg_order_value",
    "days_since_last_purchase",
    "total_spending",
    "return_frequency",
    "customer_lifetime_days",
]


def build_churn_features(
    customers_df: pd.DataFrame,
    orders_df: pd.DataFrame,
    churn_horizon_days: int = 90,
) -> pd.DataFrame:
    """Build leak-free RFM features before cutoff_date and churn label after cutoff_date."""
    orders = orders_df.copy()
    orders["order_date"] = pd.to_datetime(orders["order_date"])
    max_date = orders["order_date"].max()
    cutoff_date = max_date - pd.Timedelta(days=churn_horizon_days)

    hist_orders = orders[orders["order_date"] <= cutoff_date]
    future_orders = orders[orders["order_date"] > cutoff_date]
    active_in_future = set(future_orders["customer_id"].unique())

    agg = hist_orders.groupby("customer_id").agg(
        purchase_frequency=("order_id", "count"),
        avg_order_value=("total_amount", "mean"),
        total_spending=("total_amount", "sum"),
        last_order=("order_date", "max"),
        first_order=("order_date", "min"),
        returned_orders=("status", lambda s: int((s == "RETURNED").sum())),
    )

    df = customers_df[["customer_id"]].merge(agg, on="customer_id", how="left")
    df["purchase_frequency"] = df["purchase_frequency"].fillna(0).astype(float)
    df["avg_order_value"] = df["avg_order_value"].fillna(0.0).astype(float)
    df["total_spending"] = df["total_spending"].fillna(0.0).astype(float)
    df["returned_orders"] = df["returned_orders"].fillna(0).astype(float)

    df["return_frequency"] = np.where(
        df["purchase_frequency"] > 0,
        df["returned_orders"] / df["purchase_frequency"],
        0.0,
    )
    df["days_since_last_purchase"] = np.where(
        df["last_order"].notna(),
        (cutoff_date - df["last_order"]).dt.days,
        365.0,
    )
    df["customer_lifetime_days"] = np.where(
        df["first_order"].notna(),
        (cutoff_date - df["first_order"]).dt.days,
        0.0,
    )

    # Target: 1 if customer made ZERO orders in the post-cutoff observation window
    df["is_churned"] = (~df["customer_id"].isin(active_in_future)).astype(int)
    return df


def train_churn_models(
    data_dir: Path | str = "data/raw",
    models_dir: Path | str = "models",
    seed: int = 42,
) -> dict[str, Any]:
    """Train, tune, compare LR / RF / XGBoost and register the best churn model."""
    d_dir = Path(data_dir)
    m_dir = Path(models_dir)
    m_dir.mkdir(parents=True, exist_ok=True)

    customers = pd.read_csv(d_dir / "customers.csv")
    orders = pd.read_csv(d_dir / "orders.csv")
    dataset_version = compute_dataset_version([d_dir / "customers.csv", d_dir / "orders.csv"])

    feat_df = build_churn_features(customers, orders)
    X = feat_df[CHURN_FEATURES].to_numpy(dtype=float)
    y = feat_df["is_churned"].to_numpy(dtype=int)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=seed, stratify=y
    )

    cv = StratifiedKFold(n_splits=3, shuffle=True, random_state=seed)
    candidates: dict[str, tuple[Any, dict[str, list[Any]]]] = {
        "logistic_regression": (
            Pipeline([("scaler", StandardScaler()), ("clf", LogisticRegression(max_iter=500, random_state=seed))]),
            {"clf__C": [0.1, 1.0, 10.0]},
        ),
        "random_forest": (
            RandomForestClassifier(random_state=seed, n_jobs=-1),
            {"n_estimators": [50, 100], "max_depth": [4, 8]},
        ),
    }

    try:
        from xgboost import XGBClassifier  # type: ignore

        candidates["xgboost"] = (
            XGBClassifier(random_state=seed, eval_metric="logloss", n_jobs=2),
            {"n_estimators": [50, 100], "max_depth": [3, 5], "learning_rate": [0.05, 0.1]},
        )
    except Exception:
        pass

    comparisons: list[dict[str, Any]] = []
    best_model = None
    best_name = ""
    best_auc = -1.0
    best_metrics: dict[str, float] = {}
    best_params: dict[str, Any] = {}

    for name, (estimator, grid) in candidates.items():
        search = GridSearchCV(estimator, grid, cv=cv, scoring="roc_auc", n_jobs=1)
        search.fit(X_train, y_train)
        model = search.best_estimator_

        y_pred = model.predict(X_test)
        y_prob = model.predict_proba(X_test)[:, 1]
        roc_auc = float(roc_auc_score(y_test, y_prob))

        metrics = {
            "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
            "precision": round(float(precision_score(y_test, y_pred, zero_division=0)), 4),
            "recall": round(float(recall_score(y_test, y_pred, zero_division=0)), 4),
            "f1_score": round(float(f1_score(y_test, y_pred, zero_division=0)), 4),
            "roc_auc": round(roc_auc, 4),
        }
        cm = confusion_matrix(y_test, y_pred).tolist()
        comparisons.append(
            {
                "algorithm": name,
                "best_params": search.best_params_,
                "metrics": metrics,
                "confusion_matrix": cm,
            }
        )

        if roc_auc > best_auc:
            best_auc = roc_auc
            best_model = model
            best_name = name
            best_metrics = metrics
            best_params = search.best_params_

    # Feature importance
    importances: dict[str, float] = {}
    if hasattr(best_model, "feature_importances_"):
        importances = {
            f: round(float(v), 4)
            for f, v in zip(CHURN_FEATURES, best_model.feature_importances_)
        }
    elif hasattr(best_model, "named_steps") and hasattr(best_model.named_steps["clf"], "coef_"):
        coefs = np.abs(best_model.named_steps["clf"].coef_[0])
        importances = {f: round(float(v), 4) for f, v in zip(CHURN_FEATURES, coefs)}

    reg_entry = log_and_register_model(
        model_name="churn_model",
        model_obj={"model": best_model, "features": CHURN_FEATURES, "algorithm": best_name},
        params={"algorithm": best_name, **best_params},
        metrics=best_metrics,
        primary_metric="roc_auc",
        higher_is_better=True,
        feature_names=CHURN_FEATURES,
        dataset_version=dataset_version,
        models_dir=m_dir,
    )

    report = {
        "best_algorithm": best_name,
        "best_metrics": best_metrics,
        "feature_importance": importances,
        "model_comparisons": comparisons,
        "registry_version": reg_entry["version"],
        "registry_stage": reg_entry["stage"],
        "target_definition": "No orders in the 90-day post-cutoff observation window",
    }
    (m_dir / "churn_metrics.json").write_text(json.dumps(report, indent=2))
    return report


def predict_churn_risk(features: dict[str, float], models_dir: Path | str = "models") -> dict[str, Any]:
    """Predict churn probability and risk tier for a single customer feature dict."""
    import joblib

    bundle = joblib.load(Path(models_dir) / "churn_model.joblib")
    model = bundle["model"]
    ordered = np.array([[float(features.get(f, 0.0)) for f in bundle["features"]]])
    prob = float(model.predict_proba(ordered)[0, 1])
    risk = "HIGH" if prob >= 0.7 else "MEDIUM" if prob >= 0.4 else "LOW"
    return {
        "churn_probability": round(prob, 4),
        "risk_classification": risk,
        "algorithm": bundle.get("algorithm", "unknown"),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train Customer Churn Prediction models.")
    parser.add_argument("--data-dir", default="data/raw")
    parser.add_argument("--models-dir", default="models")
    args = parser.parse_args()
    res = train_churn_models(args.data_dir, args.models_dir)
    print("Churn training complete:", json.dumps(res["best_metrics"], indent=2))
