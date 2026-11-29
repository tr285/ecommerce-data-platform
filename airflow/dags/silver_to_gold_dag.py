"""Airflow DAG: Silver to Gold analytical tables transformation."""

from airflow import DAG
from airflow.operators.python import PythonOperator

from airflow.dags.common import DEFAULT_ARGS, PROJECT_ROOT


def _run_gold(**context) -> None:
    from src.transformation.gold_pipeline import build_gold_tables

    build_gold_tables(
        silver_dir=PROJECT_ROOT / "spark" / "silver",
        gold_dir=PROJECT_ROOT / "spark" / "gold",
    )


with DAG(
    dag_id="silver_to_gold_dag",
    default_args=DEFAULT_ARGS,
    description="Build 6 Gold business analytical tables from Silver Lakehouse.",
    schedule="@daily",
    catchup=False,
    tags=["spark", "gold", "analytics"],
) as dag:
    silver_to_gold = PythonOperator(
        task_id="build_gold_analytical_tables",
        python_callable=_run_gold,
    )
