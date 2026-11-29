"""Syntax and structure tests for all 8 Airflow DAGs."""

import ast
from pathlib import Path

EXPECTED_DAGS = [
    "ecommerce_ingestion_dag.py",
    "bronze_to_silver_dag.py",
    "silver_to_gold_dag.py",
    "customer_churn_training_dag.py",
    "fraud_detection_dag.py",
    "recommendation_training_dag.py",
    "sales_forecasting_dag.py",
    "model_monitoring_dag.py",
]


def test_all_airflow_dags_present_and_valid_syntax() -> None:
    dags_dir = Path("airflow/dags")
    for dag_file in EXPECTED_DAGS:
        path = dags_dir / dag_file
        assert path.exists(), f"Missing DAG: {dag_file}"
        tree = ast.parse(path.read_text(), filename=str(path))
        assert tree is not None
