"""Unit and integration tests for all 4 ML pipelines and MLOps registry/drift."""

from pathlib import Path

from src.ingestion.data_generator import generate_all_datasets
from src.ml.churn_pipeline import predict_churn_risk, train_churn_models
from src.ml.forecasting_pipeline import generate_sales_forecast, train_forecasting_models
from src.ml.fraud_pipeline import score_payment_anomaly, train_fraud_models
from src.ml.recommendation_pipeline import recommend_for_customer, train_recommendation_model
from src.mlops.drift import run_drift_monitoring
from src.mlops.registry import list_registered_models, rollback_model


def test_all_ml_pipelines_and_mlops(tmp_path: Path) -> None:
    data_dir = tmp_path / "raw"
    models_dir = tmp_path / "models"
    generate_all_datasets(n_orders=1200, output_dir=data_dir, seed=42)

    # 1. Churn
    churn_rep = train_churn_models(data_dir=data_dir, models_dir=models_dir, seed=42)
    assert "roc_auc" in churn_rep["best_metrics"]
    pred = predict_churn_risk(
        {
            "purchase_frequency": 1,
            "avg_order_value": 45.0,
            "days_since_last_purchase": 180,
            "total_spending": 45.0,
            "return_frequency": 0.5,
            "customer_lifetime_days": 200,
        },
        models_dir=models_dir,
    )
    assert 0.0 <= pred["churn_probability"] <= 1.0
    assert pred["risk_classification"] in {"LOW", "MEDIUM", "HIGH"}

    # 2. Fraud / Anomaly
    fraud_rep = train_fraud_models(data_dir=data_dir, models_dir=models_dir, seed=42)
    assert fraud_rep["mode"] == "unsupervised_anomaly_detection"
    score = score_payment_anomaly(
        {
            "payment_amount": 9500.0,
            "amount_to_customer_avg_ratio": 8.0,
            "tx_count_customer": 5,
            "time_since_prev_tx_min": 2.0,
            "payment_status": "FAILED",
            "payment_method": "CREDIT_CARD",
        },
        models_dir=models_dir,
    )
    assert 0.0 <= score["anomaly_score"] <= 1.0

    # 3. Recommendations
    rec_rep = train_recommendation_model(data_dir=data_dir, models_dir=models_dir, k=5, seed=42)
    assert "ndcg_at_5" in rec_rep["metrics"]
    recs = recommend_for_customer(customer_id=1, top_n=5, models_dir=models_dir)
    assert len(recs["recommendations"]) == 5

    # 4. Forecasting
    fc_rep = train_forecasting_models(data_dir=data_dir, models_dir=models_dir, horizon_days=7, seed=42)
    assert "rmse" in fc_rep["best_metrics"]
    fc = generate_sales_forecast(days=7, models_dir=models_dir)
    assert len(fc["daily_forecasts"]) == 7

    # 5. Registry + Rollback + Drift
    reg = list_registered_models(models_dir=models_dir)
    assert "churn_model" in reg["models"]
    # Train second version of churn model and test rollback to v1
    train_churn_models(data_dir=data_dir, models_dir=models_dir, seed=42)
    rolled = rollback_model("churn_model", target_version=1, models_dir=models_dir)
    assert rolled["version"] == 1 and rolled["stage"] == "Production"

    drift = run_drift_monitoring(data_dir=data_dir, report_path=models_dir / "drift_report.json")
    assert len(drift["features"]) == 2
