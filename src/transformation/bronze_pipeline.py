"""Bronze layer batch ingestion: raw CSV/PostgreSQL -> Bronze Lakehouse."""

from __future__ import annotations

import argparse
from pathlib import Path

from pyspark.sql import SparkSession
from pyspark.sql.functions import current_timestamp, lit

from src.transformation.spark_session import get_spark_session, write_lakehouse_table

ENTITIES = [
    "customers",
    "products",
    "orders",
    "order_items",
    "payments",
    "inventory",
    "reviews",
    "clickstream",
]

DEFAULT_RAW_DIR = Path("data/raw")
DEFAULT_BRONZE_DIR = Path("spark/bronze")


def ingest_entity_to_bronze(
    spark: SparkSession,
    entity: str,
    raw_dir: Path = DEFAULT_RAW_DIR,
    bronze_dir: Path = DEFAULT_BRONZE_DIR,
    source_system: str = "csv_batch",
) -> dict[str, str | int]:
    """Ingest a single raw CSV entity into the Bronze layer with metadata."""
    csv_path = raw_dir / f"{entity}.csv"
    if not csv_path.exists():
        raise FileNotFoundError(f"Raw file not found: {csv_path}")

    df = (
        spark.read.option("header", "true")
        .option("inferSchema", "true")
        .csv(str(csv_path))
        .withColumn("ingested_at", current_timestamp())
        .withColumn("source_system", lit(source_system))
        .withColumn("source_file", lit(csv_path.name))
    )

    target_path = bronze_dir / entity
    fmt = write_lakehouse_table(df, target_path, mode="overwrite")
    return {"entity": entity, "rows": df.count(), "format": fmt, "path": str(target_path)}


def run_bronze_pipeline(
    raw_dir: Path | str = DEFAULT_RAW_DIR,
    bronze_dir: Path | str = DEFAULT_BRONZE_DIR,
) -> list[dict[str, str | int]]:
    """Run Bronze ingestion for all available e-commerce entities."""
    spark = get_spark_session("EcommerceBronzeBatch")
    results = []
    try:
        for entity in ENTITIES:
            csv_path = Path(raw_dir) / f"{entity}.csv"
            if csv_path.exists():
                results.append(
                    ingest_entity_to_bronze(spark, entity, Path(raw_dir), Path(bronze_dir))
                )
    finally:
        spark.stop()
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Bronze batch ingestion.")
    parser.add_argument("--raw-dir", default=str(DEFAULT_RAW_DIR))
    parser.add_argument("--bronze-dir", default=str(DEFAULT_BRONZE_DIR))
    args = parser.parse_args()

    res = run_bronze_pipeline(args.raw_dir, args.bronze_dir)
    for item in res:
        print(f"Bronze [{item['entity']}]: {item['rows']} rows ({item['format']})")
