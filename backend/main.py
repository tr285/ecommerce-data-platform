"""FastAPI backend for the E-Commerce Data & AI Platform."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from backend.config import settings
from backend.data_service import (
    get_daily_payments,
    get_paginated_customers,
    get_paginated_orders,
    get_paginated_payments,
    get_paginated_products,
    get_payment_methods,
    get_payment_summary,
    get_pipeline_status,
    get_recent_events,
    get_sales_analytics,
    get_warehouse_status_summary,
    refresh_all_snapshots,
)
from backend.databricks_client import get_snapshot_store
from backend.schemas import (
    ChurnPredictRequest,
    ForecastRequest,
    FraudDetectRequest,
    RecommendRequest,
    RollbackRequest,
)
from src.ml.churn_pipeline import predict_churn_risk
from src.ml.forecasting_pipeline import generate_sales_forecast
from src.ml.fraud_pipeline import score_payment_anomaly
from src.ml.recommendation_pipeline import recommend_for_customer
from src.mlops.drift import run_drift_monitoring
from src.mlops.registry import list_registered_models, rollback_model

logging.basicConfig(
    level=logging.INFO,
    format='{"time":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","message":"%(message)s"}',
)
logger = logging.getLogger("ecommerce.api")

app = FastAPI(
    title=settings.app_title,
    description="End-to-end E-Commerce Data Lakehouse, Analytics, and ML Inference API",
    version=settings.app_version,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


def verify_api_key(x_api_key: str | None = Header(default=None)) -> None:
    """Protect administrative/write endpoints when API_AUTH_KEY is configured."""
    if settings.api_auth_key and x_api_key != settings.api_auth_key:
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key header.")


@app.get("/")
def root() -> dict[str, Any]:
    return {
        "application": settings.app_title,
        "version": settings.app_version,
        "status": "running",
        "data_source": "Databricks Gold Delta" if settings.use_databricks else "Local Lakehouse & CSV",
    }


@app.get("/health")
@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "healthy",
        "data_source": "databricks" if settings.use_databricks else "local",
        "models_available": settings.models_dir.exists(),
    }


# ---------------------------------------------------------
# Legacy + Core Payment Endpoints (preserved)
# ---------------------------------------------------------
@app.get("/api/summary")
def api_summary() -> list[dict[str, Any]]:
    return get_payment_summary()


@app.get("/api/payment-methods")
def api_payment_methods() -> list[dict[str, Any]]:
    return get_payment_methods()


@app.get("/api/daily-payments")
def api_daily_payments() -> list[dict[str, Any]]:
    return get_daily_payments()


# ---------------------------------------------------------
# Data APIs
# ---------------------------------------------------------
@app.get("/api/sales")
def api_sales(
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
) -> dict[str, Any]:
    return get_sales_analytics(start_date=start_date, end_date=end_date)


@app.get("/api/customers")
def api_customers(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str = Query(default=""),
    segment: str = Query(default=""),
) -> dict[str, Any]:
    return get_paginated_customers(page=page, page_size=page_size, search=search, segment=segment)


@app.get("/api/products")
def api_products(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str = Query(default=""),
    category: str = Query(default=""),
) -> dict[str, Any]:
    return get_paginated_products(page=page, page_size=page_size, search=search, category=category)


@app.get("/api/orders")
def api_orders(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    status: str = Query(default=""),
) -> dict[str, Any]:
    return get_paginated_orders(page=page, page_size=page_size, status=status)


@app.get("/api/payments")
def api_payments(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    method: str = Query(default=""),
    status: str = Query(default=""),
) -> dict[str, Any]:
    return get_paginated_payments(page=page, page_size=page_size, method=method, status=status)


@app.get("/api/events/recent")
def api_recent_events(limit: int = Query(default=25, ge=1, le=100)) -> list[dict[str, Any]]:
    return get_recent_events(limit=limit)


@app.get("/api/pipeline/status")
def api_pipeline_status() -> dict[str, Any]:
    return get_pipeline_status()


@app.get("/api/warehouse/status")
def api_warehouse_status() -> dict[str, Any]:
    return get_warehouse_status_summary()


@app.post("/api/dashboard/refresh")
def api_dashboard_refresh() -> dict[str, Any]:
    return refresh_all_snapshots()


@app.get("/api/snapshots/latest")
def api_latest_snapshots() -> dict[str, Any]:
    store = get_snapshot_store()
    return {
        key: store.get_latest_snapshot(key)
        for key in ["summary", "payment_methods", "daily_payments", "sales"]
    }


# ---------------------------------------------------------
# ML Inference APIs
# ---------------------------------------------------------
@app.post("/api/ml/churn/predict")
def api_predict_churn(payload: ChurnPredictRequest) -> dict[str, Any]:
    try:
        res = predict_churn_risk(payload.model_dump(), models_dir=settings.models_dir)
        get_snapshot_store().save_ml_prediction("churn", payload.model_dump(), res)
        return res
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail="Churn model not trained yet.") from exc


@app.post("/api/ml/fraud/detect")
def api_detect_fraud(payload: FraudDetectRequest) -> dict[str, Any]:
    try:
        res = score_payment_anomaly(payload.model_dump(), models_dir=settings.models_dir)
        get_snapshot_store().save_ml_prediction("fraud", payload.model_dump(), res)
        return res
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail="Fraud model not trained yet.") from exc


@app.post("/api/ml/recommend")
def api_recommend(payload: RecommendRequest) -> dict[str, Any]:
    try:
        res = recommend_for_customer(
            customer_id=payload.customer_id,
            top_n=payload.top_n,
            models_dir=settings.models_dir,
        )
        get_snapshot_store().save_ml_prediction("recommendation", payload.model_dump(), res)
        return res
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail="Recommendation model not trained yet.") from exc


@app.post("/api/ml/forecast")
def api_forecast(payload: ForecastRequest) -> dict[str, Any]:
    try:
        res = generate_sales_forecast(days=payload.days, models_dir=settings.models_dir)
        get_snapshot_store().save_ml_prediction("forecast", payload.model_dump(), res)
        return res
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail="Forecasting model not trained yet.") from exc


@app.get("/api/ml/history")
def api_ml_history(
    prediction_type: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
) -> list[dict[str, Any]]:
    return get_snapshot_store().get_ml_predictions(prediction_type=prediction_type, limit=limit)


# ---------------------------------------------------------
# MLOps Monitoring APIs
# ---------------------------------------------------------
@app.get("/api/ml/models")
def api_list_models() -> dict[str, Any]:
    return list_registered_models(models_dir=settings.models_dir)


@app.post("/api/ml/models/{model_name}/rollback", dependencies=[Depends(verify_api_key)])
def api_rollback_model(model_name: str, payload: RollbackRequest) -> dict[str, Any]:
    try:
        return rollback_model(model_name, payload.target_version, models_dir=settings.models_dir)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/ml/metrics")
def api_ml_metrics() -> dict[str, Any]:
    metrics: dict[str, Any] = {}
    for key, fname in [
        ("churn", "churn_metrics.json"),
        ("fraud", "fraud_metrics.json"),
        ("recommendation", "recommendation_metrics.json"),
        ("forecast", "forecast_metrics.json"),
    ]:
        p = settings.models_dir / fname
        if p.exists():
            metrics[key] = json.loads(p.read_text())
    return metrics


@app.get("/api/ml/drift")
def api_ml_drift() -> dict[str, Any]:
    drift_file = settings.models_dir / "drift_report.json"
    if drift_file.exists():
        return json.loads(drift_file.read_text())
    return run_drift_monitoring(data_dir=settings.data_dir, report_path=drift_file)
