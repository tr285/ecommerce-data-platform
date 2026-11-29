"""Airflow DAG: Model drift and performance monitoring."""

from airflow import DAG
from airflow.operators.python import PythonOperator

from airflow.dags.common import DEFAULT_ARGS, PROJECT_ROOT


def _monitor_drift(**context) -> None:
    from src.mlops.drift import run_drift_monitoring

    run_drift_monitoring(data_dir=PROJECT_ROOT / "data" / "raw")


with DAG(
    dag_id="model_monitoring_dag",
    default_args=DEFAULT_ARGS,
    description="Compute feature and prediction drift metrics for deployed models.",
    schedule="@daily",
    catchup=False,
    tags=["mlops", "drift", "monitoring"],
) as dag:
    monitor_drift = PythonOperator(
        task_id="compute_model_drift",
        python_callable=_monitor_drift,
    )
