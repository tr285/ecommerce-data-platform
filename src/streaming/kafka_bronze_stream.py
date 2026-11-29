"""Spark Structured Streaming consumer for Kafka ecommerce.* topics -> Bronze."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from pyspark.sql.functions import col, current_timestamp, from_json, lit
from pyspark.sql.types import DoubleType, IntegerType, StringType, StructField, StructType

from src.transformation.spark_session import get_spark_session, is_delta_available

PAYMENT_SCHEMA = StructType(
    [
        StructField("event_id", StringType(), True),
        StructField("event_timestamp", StringType(), True),
        StructField("payment_id", IntegerType(), True),
        StructField("order_id", IntegerType(), True),
        StructField("payment_method", StringType(), True),
        StructField("payment_status", StringType(), True),
        StructField("payment_amount", DoubleType(), True),
        StructField("payment_timestamp", StringType(), True),
    ]
)


def start_kafka_bronze_stream(
    topic: str = "ecommerce.payments",
    bootstrap_servers: str | None = None,
    output_path: str = "spark/bronze/stream_payments",
    checkpoint_path: str = "spark/bronze/checkpoints/stream_payments",
    trigger_once: bool = False,
) -> None:
    """Stream JSON events from Kafka into Bronze Lakehouse with checkpointing."""
    servers = bootstrap_servers or os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9094")
    spark = get_spark_session("KafkaBronzeStream")

    Path(output_path).mkdir(parents=True, exist_ok=True)
    Path(checkpoint_path).mkdir(parents=True, exist_ok=True)

    fmt = "delta" if is_delta_available(spark) else "parquet"

    kafka_df = (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", servers)
        .option("subscribe", topic)
        .option("startingOffsets", "earliest")
        .option("failOnDataLoss", "false")
        .load()
    )

    parsed_df = (
        kafka_df.select(
            from_json(col("value").cast("string"), PAYMENT_SCHEMA).alias("data"),
            col("topic").alias("kafka_topic"),
            col("partition").alias("kafka_partition"),
            col("offset").alias("kafka_offset"),
        )
        .select("data.*", "kafka_topic", "kafka_partition", "kafka_offset")
        .withColumn("ingested_at", current_timestamp())
        .withColumn("source_system", lit("kafka_stream"))
    )

    writer = (
        parsed_df.writeStream.format(fmt)
        .outputMode("append")
        .option("checkpointLocation", checkpoint_path)
        .option("path", output_path)
    )
    if trigger_once:
        writer = writer.trigger(availableNow=True)

    query = writer.start()
    query.awaitTermination()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Spark Structured Streaming from Kafka.")
    parser.add_argument("--topic", default="ecommerce.payments")
    parser.add_argument("--trigger-once", action="store_true")
    args = parser.parse_args()
    start_kafka_bronze_stream(topic=args.topic, trigger_once=args.trigger_once)
