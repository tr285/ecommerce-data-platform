"""Kafka consumer with consumer groups, idempotency, retries, and DLQ routing."""

from __future__ import annotations

import argparse
import json
import logging
import os
from pathlib import Path
from typing import Any, Callable

from src.streaming.kafka_schemas import TOPICS, DeadLetterEvent, validate_event

logger = logging.getLogger(__name__)


class IdempotencyStore:
    """Tracks processed event IDs to prevent duplicate event processing."""

    def __init__(self) -> None:
        self._seen: set[str] = set()

    def is_duplicate(self, event_id: str) -> bool:
        return event_id in self._seen

    def mark_processed(self, event_id: str) -> None:
        self._seen.add(event_id)


class EcommerceKafkaConsumer:
    """Resilient Kafka consumer with validation, deduplication, and DLQ."""

    def __init__(
        self,
        topics: list[str],
        group_id: str = "ecommerce-platform-consumer",
        bootstrap_servers: str | None = None,
        max_retries: int = 3,
        dlq_topic: str = TOPICS["dlq"],
        idempotency_store: IdempotencyStore | None = None,
        consumer_client: Any = None,
        dlq_producer: Any = None,
    ) -> None:
        self.topics = topics
        self.group_id = group_id
        self.bootstrap_servers = bootstrap_servers or os.getenv(
            "KAFKA_BOOTSTRAP_SERVERS", "localhost:9094"
        )
        self.max_retries = max_retries
        self.dlq_topic = dlq_topic
        self.idempotency_store = idempotency_store or IdempotencyStore()
        self._consumer = consumer_client
        self._dlq_producer = dlq_producer

    def _get_consumer(self) -> Any:
        if self._consumer is None:
            from kafka import KafkaConsumer  # type: ignore

            self._consumer = KafkaConsumer(
                *self.topics,
                bootstrap_servers=self.bootstrap_servers,
                group_id=self.group_id,
                enable_auto_commit=False,
                auto_offset_reset="earliest",
                value_deserializer=lambda v: v.decode("utf-8"),
            )
        return self._consumer

    def _send_to_dlq(self, topic: str, raw_payload: str, error_reason: str, retries: int) -> None:
        dlq_event = DeadLetterEvent(
            original_topic=topic,
            error_reason=error_reason,
            raw_payload=raw_payload,
            retry_count=retries,
        ).model_dump(mode="json")

        if self._dlq_producer is not None:
            self._dlq_producer.send(self.dlq_topic, value=dlq_event)
        else:
            logger.error("DLQ [%s]: %s", self.dlq_topic, dlq_event)

    def process_message(
        self,
        topic: str,
        raw_value: str | bytes | dict[str, Any],
        handler: Callable[[dict[str, Any]], None],
    ) -> str:
        """Validate, deduplicate, and process a single message.

        Returns one of: 'processed', 'duplicate', 'dlq'.
        """
        raw_str = (
            raw_value.decode("utf-8")
            if isinstance(raw_value, bytes)
            else json.dumps(raw_value)
            if isinstance(raw_value, dict)
            else raw_value
        )

        try:
            payload = raw_value if isinstance(raw_value, dict) else json.loads(raw_str)
            validated = validate_event(topic, payload)
            data = validated.model_dump(mode="json")
        except Exception as exc:
            self._send_to_dlq(topic, raw_str, f"Validation/Deserialization error: {exc}", 0)
            return "dlq"

        event_id = str(data["event_id"])
        if self.idempotency_store.is_duplicate(event_id):
            return "duplicate"

        for attempt in range(1, self.max_retries + 1):
            try:
                handler(data)
                self.idempotency_store.mark_processed(event_id)
                return "processed"
            except Exception as exc:
                if attempt == self.max_retries:
                    self._send_to_dlq(topic, raw_str, f"Handler error: {exc}", attempt)
                    return "dlq"

        return "dlq"

    def poll_once(
        self,
        handler: Callable[[dict[str, Any]], None],
        timeout_ms: int = 1000,
    ) -> dict[str, int]:
        """Poll a single batch from Kafka and commit offsets after processing."""
        consumer = self._get_consumer()
        records = consumer.poll(timeout_ms=timeout_ms)
        stats = {"processed": 0, "duplicate": 0, "dlq": 0}

        for tp, messages in records.items():
            for msg in messages:
                outcome = self.process_message(tp.topic, msg.value, handler)
                stats[outcome] += 1

        if records:
            consumer.commit()
        return stats

    def close(self) -> None:
        if self._consumer is not None and hasattr(self._consumer, "close"):
            self._consumer.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Kafka consumer for e-commerce topics.")
    parser.add_argument("--topic", default=TOPICS["payments"])
    parser.add_argument("--group-id", default="ecommerce-payments-group")
    args = parser.parse_args()

    consumer = EcommerceKafkaConsumer(topics=[args.topic], group_id=args.group_id)
    try:
        stats = consumer.poll_once(handler=lambda evt: print("Consumed:", evt))
        print("Poll stats:", stats)
    finally:
        consumer.close()
