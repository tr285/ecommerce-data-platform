"""Unit tests for Kafka schemas, producer, consumer, idempotency, and DLQ."""

from datetime import datetime
from unittest.mock import MagicMock

import pytest

from src.streaming.kafka_consumer import EcommerceKafkaConsumer, IdempotencyStore
from src.streaming.kafka_producer import EcommerceKafkaProducer
from src.streaming.kafka_schemas import TOPICS, validate_event


def test_validate_payment_event_normalizes_case() -> None:
    evt = validate_event(
        TOPICS["payments"],
        {
            "payment_id": 1,
            "order_id": 10,
            "payment_method": "  upi ",
            "payment_status": "success",
            "payment_amount": 199.5,
            "payment_timestamp": datetime(2026, 11, 1, 10, 0, 0),
        },
    )
    assert evt.payment_method == "UPI"
    assert evt.payment_status == "SUCCESS"


def test_producer_retries_and_succeeds() -> None:
    mock_client = MagicMock()
    future_ok = MagicMock()
    future_ok.get.return_value = True
    mock_client.send.side_effect = [RuntimeError("broker busy"), future_ok]

    producer = EcommerceKafkaProducer(
        max_retries=2, retry_backoff_sec=0.01, producer_client=mock_client
    )
    data = producer.send_event(
        TOPICS["orders"],
        {
            "order_id": 1,
            "customer_id": 2,
            "order_date": "2026-11-01T10:00:00",
            "total_amount": 150.0,
            "status": "COMPLETED",
        },
        key=1,
    )
    assert data["order_id"] == 1
    assert mock_client.send.call_count == 2


def test_consumer_idempotency_and_dlq() -> None:
    dlq_producer = MagicMock()
    store = IdempotencyStore()
    consumer = EcommerceKafkaConsumer(
        topics=[TOPICS["payments"]],
        idempotency_store=store,
        dlq_producer=dlq_producer,
        max_retries=2,
    )

    processed_events = []
    valid_payload = {
        "event_id": "evt-001",
        "payment_id": 1,
        "order_id": 1,
        "payment_method": "CREDIT_CARD",
        "payment_status": "SUCCESS",
        "payment_amount": 50.0,
        "payment_timestamp": "2026-11-01T10:00:00",
    }

    assert consumer.process_message(TOPICS["payments"], valid_payload, processed_events.append) == "processed"
    assert consumer.process_message(TOPICS["payments"], valid_payload, processed_events.append) == "duplicate"
    assert len(processed_events) == 1

    # Invalid payload routes to DLQ
    assert consumer.process_message(TOPICS["payments"], '{"bad": "data"}', processed_events.append) == "dlq"
    assert dlq_producer.send.call_count == 1
