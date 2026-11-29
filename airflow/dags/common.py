"""Shared Airflow DAG defaults, callbacks, and path helpers."""

from __future__ import annotations

import logging
import sys
from datetime import datetime, timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

logger = logging.getLogger("airflow.ecommerce")


def on_failure_callback(context: dict) -> None:
    """Log structured alert when an Airflow task fails."""
    ti = context.get("task_instance")
    dag_id = getattr(ti, "dag_id", "unknown_dag")
    task_id = getattr(ti, "task_id", "unknown_task")
    exc = context.get("exception")
    logger.error("ALERT: DAG=%s Task=%s failed with exception=%s", dag_id, task_id, exc)


DEFAULT_ARGS = {
    "owner": "data-engineering",
    "depends_on_past": False,
    "start_date": datetime(2026, 1, 1),
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "on_failure_callback": on_failure_callback,
}
