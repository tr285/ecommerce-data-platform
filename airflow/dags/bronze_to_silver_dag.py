"""Airflow DAG: Bronze to Silver Lakehouse transformation."""

from airflow import DAG
from airflow.operators.python import PythonOperator

from airflow.dags.common import DEFAULT_ARGS, PROJECT_ROOT


def _run_silver(**context) -> None:
    from src.transformation.silver_pipeline import run_silver_pipeline

    run_silver_pipeline(
        bronze_dir=PROJECT_ROOT / "spark" / "bronze",
        silver_dir=PROJECT_ROOT / "spark" / "silver",
    )


with DAG(
    dag_id="bronze_to_silver_dag",
    default_args=DEFAULT_ARGS,
    description="Clean, deduplicate, and enforce RI from Bronze to Silver Lakehouse.",
    schedule="@daily",
    catchup=False,
    tags=["spark", "silver", "lakehouse"],
) as dag:
    bronze_to_silver = PythonOperator(
        task_id="transform_bronze_to_silver",
        python_callable=_run_silver,
    )
