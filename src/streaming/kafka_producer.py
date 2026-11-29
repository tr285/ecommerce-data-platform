"""Kafka producer with schema validation, retries, and CSV batch publishing."""

from __future__ import annotations

import argparse
import json
import logging
import os
import time
from pathlib import Path
from typing import Any, Callable

import pandas as pd

from src.streaming.kafka_schemas import TOPICS, validate_event

logger = logging.getLogger(__name__)


class EcommerceKafkaProducer:
    """Resilient Kafka producer with schema validation and retry backoff."""

    def __init__(
        self,
        bootstrap_servers: str | None = None,
        max_retries: int = 3,
        retry_backoff_sec: float = 0.5,
        producer_client: Any = None,
    ) -> None:
        self.bootstrap_servers = bootstrap_servers or os.getenv(
            "KAFKA_BOOTSTRAP_SERVERS", "localhost:9094"
        )
        self.max_retries = max_retries
        self.retry_backoff_sec = retry_backoff_sec
        self._client = producer_client

    def _get_client(self) -> Any:
        if self._client is None:
            from kafka import KafkaProducer  # type: ignore

            self._client = KafkaProducer(
                bootstrap_servers=self.bootstrap_servers,
                value_serializer=lambda v: json.dumps(v, default=str).encode("utf-8"),
                key_serializer=lambda k: str(k).encode("utf-8") if k is not None else None,
                acks="all",
                retries=self.max_retries,
            )
        return self._client

    def send_event(
        self,
        topic: str,
        payload: dict[str, Any],
        key: str | int | None = None,
        validate: bool = True,
    ) -> dict[str, Any]:
        """Validate and publish a single event with retry handling."""
        if validate:
            validated = validate_event(topic, payload)
            data = validated.model_dump(mode="json")
        else:
            data = payload

        client = self._get_client()
        last_exc: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            try:
                future = client.send(topic, key=key, value=data)
                if hasattr(future, "get"):
                    future.get(timeout=10)
                return data
            except Exception as exc:
                last_exc = exc
                logger.warning(
                    "Kafka send failed (attempt %d/%d) for topic %s: %s",
                    attempt,
                    self.max_retries,
                    topic,
                    exc,
                )
                time.sleep(self.retry_backoff_sec * attempt)

        raise RuntimeError(f"Failed to send event to {topic}: {last_exc}") from last_exc

    def publish_csv(
        self,
        csv_path: Path | str,
        topic: str,
        key_column: str | None = None,
        limit: int | None = None,
        on_error: Callable[[dict[str, Any], Exception], None] | None = None,
    ) -> dict[str, int]:
        """Publish rows from a CSV file to a Kafka topic."""
        df = pd.read_csv(csv_path)
        if limit is not None:
            df = df.head(limit)

        sent = 0
        failed = 0
        for record in df.to_dict(orient="records"):
            key = record.get(key_column) if key_column else None
            try:
                self.send_event(topic, record, key=key, validate=True)
                sent += 1
            except Exception as exc:
                failed += 1
                if on_error:
                    on_error(record, exc)
                else:
                    logger.error("Skipping invalid record on %s: %s", topic, exc)

        self.flush()
        return {"sent": sent, "failed": failed}

    def flush(self) -> None:
        if self._client is not None and hasattr(self._client, "flush"):
            self._client.flush()

    def close(self) -> None:
        if self._client is not None and hasattr(self._client, "close"):
            self._client.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Publish CSV dataset to Kafka topic.")
    parser.add_argument("--entity", choices=list(TOPICS.keys()), default="payments")
    parser.add_argument("--csv", type=str, default=None)
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    topic = TOPICS[args.entity]
    csv_file = Path(args.csv) if args.csv else Path("data/raw") / f"{args.entity}.csv"
    producer = EcommerceKafkaProducer()
    try:
        stats = producer.publish_csv(csv_file, topic=topic, limit=args.limit)
        print(f"Published to {topic}: {stats}")
    finally:
        producer.close()
