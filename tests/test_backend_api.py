"""Integration tests for FastAPI backend Data, ML, and MLOps endpoints."""

from pathlib import Path
from fastapi.testclient import TestClient

from backend.config import settings
from backend.main import app
from src.ingestion.data_generator import generate_all_datasets
from src.ml.churn_pipeline import train_churn_models
from src.ml.forecasting_pipeline import train_forecasting_models
from src.ml.fraud_pipeline import train_fraud_models
from src.ml.recommendation_pipeline import train_recommendation_model
from src.mlops.drift import run_drift_monitoring
from src.quality.validator import run_data_quality_checks


def test_backend_end_to_end(tmp_path: Path, monkeypatch) -> None:
    data_dir = tmp_path / "raw"
    models_dir = tmp_path / "models"
    dq_path = tmp_path / "dq_report.json"

    generate_all_datasets(n_orders=400, output_dir=data_dir, seed=42)
    run_data_quality_checks(data_dir=data_dir, quarantine_dir=tmp_path / "q", report_path=dq_path)
    train_churn_models(data_dir=data_dir, models_dir=models_dir, seed=42)
    train_fraud_models(data_dir=data_dir, models_dir=models_dir, seed=42)
    train_recommendation_model(data_dir=data_dir, models_dir=models_dir, k=5, seed=42)
    train_forecasting_models(data_dir=data_dir, models_dir=models_dir, horizon_days=7, seed=42)
    run_drift_monitoring(data_dir=data_dir, report_path=models_dir / "drift_report.json")

    monkeypatch.setattr(settings, "data_dir", data_dir)
    monkeypatch.setattr(settings, "models_dir", models_dir)
    monkeypatch.setattr(settings, "dq_report_path", dq_path)
    monkeypatch.setattr(settings, "use_databricks", False)
    monkeypatch.setattr(settings, "api_auth_key", "secret-test-key")

    client = TestClient(app)

    assert client.get("/api/health").status_code == 200
    assert len(client.get("/api/summary").json()) == 1
    assert len(client.get("/api/payment-methods").json()) > 0
    assert len(client.get("/api/daily-payments").json()) > 0
    assert client.get("/api/sales").json()["kpis"]["total_orders"] == 400
    assert client.get("/api/customers?page=1&page_size=5").json()["total"] > 0
    assert client.get("/api/products?page=1&page_size=5").json()["total"] > 0
    assert client.get("/api/orders?page=1&page_size=5").json()["total"] == 400
    assert client.get("/api/payments?page=1&page_size=5").json()["total"] == 400
    assert client.get("/api/pipeline/status").json()["data_quality"]["quality_score"] == 100.0

    # ML endpoints
    churn_res = client.post("/api/ml/churn/predict", json={"days_since_last_purchase": 180})
    assert churn_res.status_code == 200
    assert "churn_probability" in churn_res.json()

    fraud_res = client.post("/api/ml/fraud/detect", json={"payment_amount": 8000.0})
    assert fraud_res.status_code == 200
    assert "anomaly_score" in fraud_res.json()

    rec_res = client.post("/api/ml/recommend", json={"customer_id": 1, "top_n": 5})
    assert rec_res.status_code == 200
    assert len(rec_res.json()["recommendations"]) == 5

    fc_res = client.post("/api/ml/forecast", json={"days": 7})
    assert fc_res.status_code == 200
    assert len(fc_res.json()["daily_forecasts"]) == 7

    # MLOps endpoints & auth check
    assert "churn_model" in client.get("/api/ml/models").json()["models"]
    assert "churn" in client.get("/api/ml/metrics").json()
    assert "features" in client.get("/api/ml/drift").json()

    unauth = client.post("/api/ml/models/churn_model/rollback", json={"target_version": 1})
    assert unauth.status_code == 401

    auth = client.post(
        "/api/ml/models/churn_model/rollback",
        json={"target_version": 1},
        headers={"X-API-Key": "secret-test-key"},
    )
    assert auth.status_code == 200
