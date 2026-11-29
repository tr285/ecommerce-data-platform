"""Pydantic event schemas and topic definitions for Kafka ingestion."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator

TOPICS = {
    "customers": "ecommerce.customers",
    "orders": "ecommerce.orders",
    "payments": "ecommerce.payments",
    "products": "ecommerce.products",
    "clickstream": "ecommerce.clickstream",
    "dlq": "ecommerce.dlq",
}


class BaseEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid4()))
    event_timestamp: datetime = Field(default_factory=datetime.utcnow)
    schema_version: str = "1.0"


class CustomerEvent(BaseEvent):
    customer_id: int
    first_name: str
    last_name: str
    email: str
    city: str | None = None
    country: str | None = None
    segment: str = "Regular"
    created_at: datetime


class ProductEvent(BaseEvent):
    product_id: int
    product_name: str
    category: str
    price: float = Field(ge=0)
    cost_price: float = Field(default=0.0, ge=0)
    stock_quantity: int = Field(default=0, ge=0)
    created_at: datetime


class OrderEvent(BaseEvent):
    order_id: int
    customer_id: int
    order_date: datetime
    total_amount: float = Field(ge=0)
    status: Literal["COMPLETED", "CANCELLED", "PENDING", "RETURNED"]


class PaymentEvent(BaseEvent):
    payment_id: int
    order_id: int
    payment_method: str
    payment_status: Literal["SUCCESS", "FAILED", "PENDING"]
    payment_amount: float = Field(ge=0)
    payment_timestamp: datetime

    @field_validator("payment_method", "payment_status", mode="before")
    @classmethod
    def normalize_upper(cls, v: Any) -> Any:
        return v.strip().upper() if isinstance(v, str) else v


class ClickstreamEventSchema(BaseEvent):
    click_event_id: int = Field(alias="event_id_seq", default=0)
    session_id: str
    customer_id: int | None = None
    product_id: int | None = None
    event_type: str
    device_type: str
    referrer: str | None = None


class DeadLetterEvent(BaseModel):
    original_topic: str
    error_reason: str
    raw_payload: str
    failed_at: datetime = Field(default_factory=datetime.utcnow)
    retry_count: int = 0


TOPIC_SCHEMA_MAP: dict[str, type[BaseModel]] = {
    TOPICS["customers"]: CustomerEvent,
    TOPICS["products"]: ProductEvent,
    TOPICS["orders"]: OrderEvent,
    TOPICS["payments"]: PaymentEvent,
    TOPICS["clickstream"]: ClickstreamEventSchema,
}


def validate_event(topic: str, payload: dict[str, Any]) -> BaseModel:
    """Validate an incoming dictionary against the topic's schema."""
    schema_cls = TOPIC_SCHEMA_MAP.get(topic)
    if schema_cls is None:
        raise ValueError(f"Unsupported Kafka topic: {topic}")
    return schema_cls.model_validate(payload)
