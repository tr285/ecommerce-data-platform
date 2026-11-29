"""Airflow DAG: Payment Fraud & Anomaly Detection pipeline."""

from airflow import DAG
from airflow.operators.python import PythonOperator

from airflow.dags.common import DEFAULT_ARGS, PROJECT_ROOT


def _train_fraud(**context) -> None:
    from src.ml.fraud_pipeline import train_fraud_models

    train_fraud_models(data_dir=PROJECT_ROOT / "data" / "raw")


with DAG(
    dag_id="fraud_detection_dag",
    default_args=DEFAULT_ARGS,
    description="Run payment anomaly and fraud detection models.",
    schedule="@daily",
    catchup=False,
    tags=["ml", "fraud", "anomaly"],
) as dag:
    train_fraud = PythonOperator(
        task_id="train_fraud_anomaly_models",
        python_callable=_train_fraud,
    )
