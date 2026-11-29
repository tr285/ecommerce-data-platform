"""Airflow DAG: Generate/Ingest e-commerce data into PostgreSQL and Bronze layer."""

from airflow import DAG
from airflow.models.param import Param
from airflow.operators.python import PythonOperator

from airflow.dags.common import DEFAULT_ARGS, PROJECT_ROOT


def _generate_and_load(**context) -> None:
    from src.ingestion.data_generator import generate_all_datasets
    from src.ingestion.postgres_loader import load_all_tables
    from src.quality.validator import run_data_quality_checks

    params = context.get("params", {})
    n_orders = int(params.get("n_orders", 10_000))
    seed = int(params.get("seed", 42))
    raw_dir = PROJECT_ROOT / "data" / "raw"

    generate_all_datasets(n_orders=n_orders, output_dir=raw_dir, seed=seed)
    run_data_quality_checks(data_dir=raw_dir)
    load_all_tables(data_dir=raw_dir, incremental=True)


def _ingest_bronze(**context) -> None:
    from src.transformation.bronze_pipeline import run_bronze_pipeline

    run_bronze_pipeline(
        raw_dir=PROJECT_ROOT / "data" / "raw",
        bronze_dir=PROJECT_ROOT / "spark" / "bronze",
    )


with DAG(
    dag_id="ecommerce_ingestion_dag",
    default_args=DEFAULT_ARGS,
    description="Ingest raw e-commerce datasets, validate quality, load PostgreSQL and Bronze.",
    schedule="@daily",
    catchup=False,
    params={"n_orders": Param(10_000, type="integer"), "seed": Param(42, type="integer")},
    tags=["ingestion", "postgres", "bronze"],
) as dag:
    ingest_raw_and_pg = PythonOperator(
        task_id="generate_validate_and_load_postgres",
        python_callable=_generate_and_load,
    )
    load_bronze = PythonOperator(
        task_id="ingest_to_bronze_lakehouse",
        python_callable=_ingest_bronze,
    )

    ingest_raw_and_pg >> load_bronze
