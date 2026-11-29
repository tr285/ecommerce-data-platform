"""Pydantic request and response schemas for FastAPI endpoints."""

from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field


class ChurnPredictRequest(BaseModel):
    purchase_frequency: float = Field(ge=0, default=3.0)
    avg_order_value: float = Field(ge=0, default=120.0)
    days_since_last_purchase: float = Field(ge=0, default=45.0)
    total_spending: float = Field(ge=0, default=360.0)
    return_frequency: float = Field(ge=0, le=1, default=0.05)
    customer_lifetime_days: float = Field(ge=0, default=240.0)


class FraudDetectRequest(BaseModel):
    payment_amount: float = Field(ge=0, default=250.0)
    amount_to_customer_avg_ratio: float = Field(ge=0, default=1.2)
    tx_count_customer: float = Field(ge=1, default=4.0)
    time_since_prev_tx_min: float = Field(ge=0, default=120.0)
    payment_status: str = "SUCCESS"
    payment_method: str = "CREDIT_CARD"


class RecommendRequest(BaseModel):
    customer_id: int = Field(ge=1)
    top_n: int = Field(ge=1, le=25, default=5)


class ForecastRequest(BaseModel):
    days: int = Field(ge=1, le=90, default=14)


class RollbackRequest(BaseModel):
    target_version: int = Field(ge=1)
