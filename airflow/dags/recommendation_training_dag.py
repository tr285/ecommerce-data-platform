"""Airflow DAG: Product Recommendation model training."""

from airflow import DAG
from airflow.operators.python import PythonOperator

from airflow.dags.common import DEFAULT_ARGS, PROJECT_ROOT


def _train_recommender(**context) -> None:
    from src.ml.recommendation_pipeline import train_recommendation_model

    train_recommendation_model(data_dir=PROJECT_ROOT / "data" / "raw")


with DAG(
    dag_id="recommendation_training_dag",
    default_args=DEFAULT_ARGS,
    description="Train hybrid collaborative + content-based product recommender.",
    schedule="@weekly",
    catchup=False,
    tags=["ml", "recommendation"],
) as dag:
    train_rec = PythonOperator(
        task_id="train_recommendation_model",
        python_callable=_train_recommender,
    )
