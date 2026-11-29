"""Airflow DAG: Sales and Demand Forecasting."""

from airflow import DAG
from airflow.operators.python import PythonOperator

from airflow.dags.common import DEFAULT_ARGS, PROJECT_ROOT


def _train_forecast(**context) -> None:
    from src.ml.forecasting_pipeline import train_forecasting_models

    train_forecasting_models(data_dir=PROJECT_ROOT / "data" / "raw")


with DAG(
    dag_id="sales_forecasting_dag",
    default_args=DEFAULT_ARGS,
    description="Train chronological sales forecasting models.",
    schedule="@daily",
    catchup=False,
    tags=["ml", "forecasting"],
) as dag:
    train_forecast = PythonOperator(
        task_id="train_sales_forecasting_models",
        python_callable=_train_forecast,
    )
