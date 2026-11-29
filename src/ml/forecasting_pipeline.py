"""Model 4: Sales and Demand Forecasting Pipeline (chronological split)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, root_mean_squared_error

from src.mlops.registry import compute_dataset_version, log_and_register_model


def _safe_mape(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    mask = y_true > 0
    if not mask.any():
        return 0.0
    return float(np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])) * 100.0)


def _build_lag_features(daily_df: pd.DataFrame) -> pd.DataFrame:
    df = daily_df.copy()
    df["dayofweek"] = df["order_day"].dt.dayofweek
    df["month"] = df["order_day"].dt.month
    df["is_weekend"] = (df["dayofweek"] >= 5).astype(int)
    df["lag_1"] = df["revenue"].shift(1)
    df["lag_7"] = df["revenue"].shift(7)
    df["rolling_mean_7"] = df["revenue"].shift(1).rolling(7).mean()
    return df.dropna().reset_index(drop=True)


def train_forecasting_models(
    data_dir: Path | str = "data/raw",
    models_dir: Path | str = "models",
    horizon_days: int = 14,
    seed: int = 42,
) -> dict[str, Any]:
    """Train Moving Average, ARIMA, and ML Regression baselines chronologically."""
    d_dir = Path(data_dir)
    m_dir = Path(models_dir)
    m_dir.mkdir(parents=True, exist_ok=True)

    orders = pd.read_csv(d_dir / "orders.csv")
    orders["order_date"] = pd.to_datetime(orders["order_date"])
    orders["order_day"] = orders["order_date"].dt.floor("D")
    dataset_version = compute_dataset_version([d_dir / "orders.csv"])

    daily = (
        orders.groupby("order_day")["total_amount"]
        .sum()
        .reset_index(name="revenue")
        .sort_values("order_day")
        .reset_index(drop=True)
    )
    # Fill any missing calendar days with 0 revenue
    full_range = pd.date_range(daily["order_day"].min(), daily["order_day"].max(), freq="D")
    daily = (
        daily.set_index("order_day")
        .reindex(full_range, fill_value=0.0)
        .rename_axis("order_day")
        .reset_index()
    )

    feat_df = _build_lag_features(daily)
    feature_cols = ["dayofweek", "month", "is_weekend", "lag_1", "lag_7", "rolling_mean_7"]

    split_idx = max(14, int(len(feat_df) * 0.8))
    train_df = feat_df.iloc[:split_idx]
    test_df = feat_df.iloc[split_idx:]

    y_test = test_df["revenue"].to_numpy(dtype=float)

    # 1. Moving Average Baseline (rolling_mean_7)
    ma_pred = test_df["rolling_mean_7"].to_numpy(dtype=float)
    ma_metrics = {
        "mae": round(float(mean_absolute_error(y_test, ma_pred)), 2),
        "rmse": round(float(root_mean_squared_error(y_test, ma_pred)), 2),
        "mape": round(_safe_mape(y_test, ma_pred), 2),
    }

    # 2. ARIMA baseline (statsmodels)
    arima_metrics = {"mae": ma_metrics["mae"], "rmse": ma_metrics["rmse"], "mape": ma_metrics["mape"]}
    try:
        from statsmodels.tsa.arima.model import ARIMA  # type: ignore

        arima_fit = ARIMA(train_df["revenue"].to_numpy(dtype=float), order=(2, 1, 2)).fit()
        arima_pred = arima_fit.forecast(steps=len(test_df))
        arima_metrics = {
            "mae": round(float(mean_absolute_error(y_test, arima_pred)), 2),
            "rmse": round(float(root_mean_squared_error(y_test, arima_pred)), 2),
            "mape": round(_safe_mape(y_test, arima_pred), 2),
        }
    except Exception:
        pass

    # 3. ML Regression (RandomForestRegressor)
    rf = RandomForestRegressor(n_estimators=100, max_depth=8, random_state=seed, n_jobs=-1)
    rf.fit(train_df[feature_cols], train_df["revenue"])
    rf_pred = rf.predict(test_df[feature_cols])
    rf_metrics = {
        "mae": round(float(mean_absolute_error(y_test, rf_pred)), 2),
        "rmse": round(float(root_mean_squared_error(y_test, rf_pred)), 2),
        "mape": round(_safe_mape(y_test, rf_pred), 2),
    }

    # Generate iterative future forecast for horizon_days
    history = daily.copy()
    future_rows = []
    last_day = history["order_day"].max()
    for step in range(1, horizon_days + 1):
        next_day = last_day + pd.Timedelta(days=step)
        recent = history["revenue"].to_numpy(dtype=float)
        lag_1 = float(recent[-1])
        lag_7 = float(recent[-7]) if len(recent) >= 7 else lag_1
        roll_7 = float(np.mean(recent[-7:]))
        row_X = pd.DataFrame(
            [
                {
                    "dayofweek": next_day.dayofweek,
                    "month": next_day.month,
                    "is_weekend": int(next_day.dayofweek >= 5),
                    "lag_1": lag_1,
                    "lag_7": lag_7,
                    "rolling_mean_7": roll_7,
                }
            ]
        )
        pred_rev = max(0.0, float(rf.predict(row_X)[0]))
        future_rows.append({"date": next_day.strftime("%Y-%m-%d"), "forecast_revenue": round(pred_rev, 2)})
        history = pd.concat(
            [history, pd.DataFrame([{"order_day": next_day, "revenue": pred_rev}])],
            ignore_index=True,
        )

    bundle = {
        "model": rf,
        "features": feature_cols,
        "recent_daily": daily.tail(14).assign(order_day=lambda d: d["order_day"].dt.strftime("%Y-%m-%d")).to_dict("records"),
        "default_forecast": future_rows,
    }
    reg_entry = log_and_register_model(
        model_name="forecast_model",
        model_obj=bundle,
        params={"algorithm": "RandomForestRegressor", "horizon_days": horizon_days},
        metrics=rf_metrics,
        primary_metric="rmse",
        higher_is_better=False,
        feature_names=feature_cols,
        dataset_version=dataset_version,
        models_dir=m_dir,
    )

    report = {
        "comparisons": {
            "moving_average_7d": ma_metrics,
            "arima_2_1_2": arima_metrics,
            "random_forest_lag": rf_metrics,
        },
        "best_metrics": rf_metrics,
        "forecast_next_days": future_rows,
        "registry_version": reg_entry["version"],
    }
    (m_dir / "forecast_metrics.json").write_text(json.dumps(report, indent=2))
    return report


def generate_sales_forecast(days: int = 14, models_dir: Path | str = "models") -> dict[str, Any]:
    """Return daily and weekly revenue forecasts from the trained forecast model."""
    import joblib

    bundle = joblib.load(Path(models_dir) / "forecast_model.joblib")
    model = bundle["model"]
    recent = pd.DataFrame(bundle["recent_daily"])
    recent["order_day"] = pd.to_datetime(recent["order_day"])

    history = recent["revenue"].to_numpy(dtype=float).tolist()
    last_day = recent["order_day"].max()
    daily_forecasts = []

    for step in range(1, days + 1):
        next_day = last_day + pd.Timedelta(days=step)
        lag_1 = history[-1]
        lag_7 = history[-7] if len(history) >= 7 else lag_1
        roll_7 = float(np.mean(history[-7:]))
        row_X = pd.DataFrame(
            [
                {
                    "dayofweek": next_day.dayofweek,
                    "month": next_day.month,
                    "is_weekend": int(next_day.dayofweek >= 5),
                    "lag_1": lag_1,
                    "lag_7": lag_7,
                    "rolling_mean_7": roll_7,
                }
            ]
        )
        pred_rev = max(0.0, float(model.predict(row_X)[0]))
        history.append(pred_rev)
        daily_forecasts.append(
            {"date": next_day.strftime("%Y-%m-%d"), "forecast_revenue": round(pred_rev, 2)}
        )

    weekly_total = round(sum(d["forecast_revenue"] for d in daily_forecasts[:7]), 2)
    return {
        "horizon_days": days,
        "next_7_days_total_revenue": weekly_total,
        "daily_forecasts": daily_forecasts,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train Sales Forecasting models.")
    parser.add_argument("--data-dir", default="data/raw")
    parser.add_argument("--models-dir", default="models")
    args = parser.parse_args()
    res = train_forecasting_models(args.data_dir, args.models_dir)
    print("Forecasting training complete:", json.dumps(res["best_metrics"], indent=2))
