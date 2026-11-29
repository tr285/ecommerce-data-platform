"""SparkSession factory and Delta Lake helpers optimized for 8GB Apple Silicon."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

from pyspark.sql import DataFrame, SparkSession

logger = logging.getLogger(__name__)


def _base_builder(app_name: str, driver_mem: str, shuffle_parts: str) -> SparkSession.Builder:
    return (
        SparkSession.builder.appName(app_name)
        .master(os.getenv("SPARK_MASTER", "local[*]"))
        .config("spark.driver.memory", driver_mem)
        .config("spark.sql.shuffle.partitions", shuffle_parts)
        .config("spark.sql.adaptive.enabled", "true")
        .config("spark.jars.ivy", "/tmp/ivy2")
    )


def get_spark_session(app_name: str = "EcommerceDataPlatform", enable_delta: bool = True) -> SparkSession:
    """Create a memory-tuned local SparkSession with optional Delta Lake support."""
    driver_mem = os.getenv("SPARK_DRIVER_MEMORY", "2g")
    shuffle_parts = os.getenv("SPARK_SHUFFLE_PARTITIONS", "4")
    use_delta = enable_delta and os.getenv("ENABLE_DELTA_LAKE", "false").lower() == "true"

    if use_delta:
        try:
            from delta import configure_spark_with_delta_pip  # type: ignore

            delta_builder = (
                _base_builder(app_name, driver_mem, shuffle_parts)
                .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
                .config(
                    "spark.sql.catalog.spark_catalog",
                    "org.apache.spark.sql.delta.catalog.DeltaCatalog",
                )
            )
            spark = configure_spark_with_delta_pip(delta_builder).getOrCreate()
            spark.sparkContext.setLogLevel("WARN")
            return spark
        except Exception as exc:
            logger.warning(
                "Delta Lake extension unavailable in local environment (%s). "
                "Falling back to standard SparkSession.",
                exc,
            )
            for key in (
                "spark.sql.extensions",
                "spark.sql.catalog.spark_catalog",
                "spark.jars.packages",
            ):
                SparkSession.builder._options.pop(key, None)

    spark = _base_builder(app_name, driver_mem, shuffle_parts).getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    return spark


def is_delta_available(spark: SparkSession) -> bool:
    """Check whether Delta Lake format is active in the current SparkSession."""
    try:
        ext = spark.conf.get("spark.sql.extensions", "")
        return "DeltaSparkSessionExtension" in ext
    except Exception:
        return False


def write_lakehouse_table(
    df: DataFrame,
    path: str | Path,
    mode: str = "overwrite",
    partition_by: list[str] | None = None,
    merge_schema: bool = True,
) -> str:
    """Write a DataFrame as Delta Lake (preferred) or Parquet fallback."""
    target = str(path)
    spark = df.sparkSession
    fmt = "delta" if is_delta_available(spark) else "parquet"

    writer = df.write.format(fmt).mode(mode)
    if merge_schema and fmt == "delta":
        writer = writer.option("mergeSchema", "true")
    if partition_by:
        writer = writer.partitionBy(*partition_by)

    try:
        writer.save(target)
        return fmt
    except Exception as exc:
        if fmt == "delta":
            logger.warning("Delta write failed (%s); falling back to parquet at %s", exc, target)
            fallback_writer = df.write.format("parquet").mode(mode)
            if partition_by:
                fallback_writer = fallback_writer.partitionBy(*partition_by)
            fallback_writer.save(target)
            return "parquet"
        raise


def merge_lakehouse_table(
    spark: SparkSession,
    source_df: DataFrame,
    target_path: str | Path,
    merge_key: str,
    partition_by: list[str] | None = None,
) -> str:
    """Perform an idempotent Delta MERGE (upsert) or Parquet overwrite fallback."""
    target = str(target_path)
    if is_delta_available(spark) and Path(target, "_delta_log").exists():
        from delta.tables import DeltaTable  # type: ignore

        delta_tbl = DeltaTable.forPath(spark, target)
        (
            delta_tbl.alias("t")
            .merge(source_df.alias("s"), f"t.{merge_key} = s.{merge_key}")
            .whenMatchedUpdateAll()
            .whenNotMatchedInsertAll()
            .execute()
        )
        return "delta_merge"

    return write_lakehouse_table(
        source_df, target_path, mode="overwrite", partition_by=partition_by
    )


def read_lakehouse_table(spark: SparkSession, path: str | Path) -> DataFrame:
    """Read a Delta or Parquet table from disk."""
    target = str(path)
    if Path(target, "_delta_log").exists():
        return spark.read.format("delta").load(target)
    return spark.read.parquet(target)
