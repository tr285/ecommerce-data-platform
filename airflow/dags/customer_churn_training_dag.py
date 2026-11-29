"""Airflow DAG: Customer Churn Prediction training & MLflow registration."""

from airflow import DAG
from airflow.operators.python import PythonOperator

from airflow.dags.common import DEFAULT_ARGS, PROJECT_ROOT


def _train_churn(**context) -> None:
    from src.ml.churn_pipeline import train_churn_models

    train_churn_models(data_dir=PROJECT_ROOT / "data" / "raw")


with DAG(
    dag_id="customer_churn_training_dag",
    default_args=DEFAULT_ARGS,
    description="Train and evaluate customer churn prediction models with MLflow.",
    schedule="@weekly",
    catchup=False,
    tags=["ml", "churn", "mlflow"],
) as dag:
    train_churn = PythonOperator(
        task_id="train_churn_models",
        python_callable=_train_churn,
    )
