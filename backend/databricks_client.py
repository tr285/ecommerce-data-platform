"""Databricks SQL Warehouse status detection, query execution, and snapshot sync."""

from __future__ import annotations

import logging
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

import requests

from backend.config import settings
from backend.snapshot_store import SnapshotStore

logger = logging.getLogger("ecommerce.databricks")

GOLD_TABLES = [
    "gold_sales_summary",
    "gold_customer_analytics",
    "gold_product_performance",
    "gold_payment_analytics",
    "gold_inventory_analytics",
    "gold_daily_revenue",
]


def _make_json_safe(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


class DatabricksWarehouseClient:
    """Handles Databricks Serverless Warehouse status detection and resilient querying."""

    def get_warehouse_status(self) -> str:
        """Detect warehouse state via Databricks REST API without waking stopped compute."""
        if not settings.use_databricks:
            return "LOCAL_MODE"

        wid = settings.warehouse_id
        if not wid or not settings.databricks_hostname or not settings.databricks_token:
            return "UNAVAILABLE"

        url = f"https://{settings.databricks_hostname}/api/2.0/sql/warehouses/{wid}"
        try:
            resp = requests.get(
                url,
                headers={"Authorization": f"Bearer {settings.databricks_token}"},
                timeout=8,
            )
            if resp.status_code == 200:
                state = str(resp.json().get("state", "UNKNOWN")).upper()
                if state in {"RUNNING", "STOPPED", "STARTING", "STOPPING"}:
                    return "STOPPED" if state == "STOPPING" else state
                return "UNAVAILABLE"
            logger.warning("Databricks warehouse status HTTP %s", resp.status_code)
            return "UNAVAILABLE"
        except Exception as exc:
            logger.warning("Failed to query Databricks warehouse status: %s", exc)
            return "UNAVAILABLE"

    def execute_query(self, query: str) -> list[dict[str, Any]]:
        """Execute a SQL statement against Databricks SQL Warehouse with timeout."""
        from databricks import sql  # type: ignore

        connection = None
        try:
            connection = sql.connect(
                server_hostname=settings.databricks_hostname,
                http_path=settings.databricks_http_path,
                access_token=settings.databricks_token,
                _socket_timeout=settings.databricks_query_timeout_sec,
            )
            with connection.cursor() as cursor:
                cursor.execute(query)
                if cursor.description is None:
                    return []
                cols = [c[0] for c in cursor.description]
                return [
                    {col: _make_json_safe(val) for col, val in zip(cols, row)}
                    for row in cursor.fetchall()
                ]
        finally:
            if connection:
                connection.close()

    def get_table_versions(self) -> dict[str, int | str]:
        """Retrieve latest Delta version for Gold tables via DESCRIBE HISTORY."""
        versions: dict[str, int | str] = {}
        catalog = settings.databricks_catalog
        schema = settings.databricks_schema
        for tbl in GOLD_TABLES:
            try:
                rows = self.execute_query(f"DESCRIBE HISTORY {catalog}.{schema}.{tbl} LIMIT 1")
                if rows and "version" in rows[0]:
                    versions[tbl] = int(rows[0]["version"])
            except Exception:
                continue
        return versions


_store_singleton: SnapshotStore | None = None
_client_singleton: DatabricksWarehouseClient | None = None


def get_snapshot_store() -> SnapshotStore:
    global _store_singleton
    if _store_singleton is None:
        _store_singleton = SnapshotStore(settings.snapshot_db_url)
    return _store_singleton


def reset_snapshot_store() -> None:
    """Dispose and reset the singleton store (used for testing DB/app restarts)."""
    global _store_singleton
    if _store_singleton is not None:
        _store_singleton.dispose()
        _store_singleton = None


def get_databricks_client() -> DatabricksWarehouseClient:
    global _client_singleton
    if _client_singleton is None:
        _client_singleton = DatabricksWarehouseClient()
    return _client_singleton


def query_with_snapshot_fallback(
    snapshot_key: str,
    databricks_query: str | None,
    local_fallback_fn: Any,
    wake_warehouse: bool = False,
) -> dict[str, Any]:
    """Query live Databricks (or local Gold data) and persist snapshot, falling back on auto-stop."""
    store = get_snapshot_store()
    client = get_databricks_client()

    if not settings.use_databricks:
        data = local_fallback_fn()
        now = datetime.now(timezone.utc)
        store.save_snapshot(
            snapshot_key=snapshot_key,
            payload=data,
            source_catalog="local",
            data_freshness=now.isoformat(),
            refreshed_at=now,
        )
        store.update_sync_state(
            warehouse_status="LOCAL_MODE",
            last_successful_refresh=now,
            last_error=None,
            data_freshness=now.isoformat(),
        )
        return {
            "data": data,
            "is_stale": False,
            "warehouse_status": "LOCAL_MODE",
            "snapshot_status": "LIVE",
            "refreshed_at": now.isoformat(),
        }

    wh_status = client.get_warehouse_status()

    # If warehouse is STOPPED or STARTING and caller did not explicitly request wake-up,
    # serve the latest persisted snapshot immediately without losing data.
    if wh_status in {"STOPPED", "STARTING", "UNAVAILABLE"} and not wake_warehouse:
        cached = store.get_latest_snapshot(snapshot_key)
        store.update_sync_state(warehouse_status=wh_status)
        if cached is not None:
            return {
                "data": cached["payload"],
                "is_stale": True,
                "warehouse_status": wh_status,
                "snapshot_status": "CACHED_SNAPSHOT",
                "refreshed_at": cached["refreshed_at"],
                "data_freshness": cached["data_freshness"],
                "source_table_versions": cached["source_table_versions"],
            }

    # Attempt live Databricks query (auto-starts Serverless Starter Warehouse if permitted)
    if databricks_query:
        try:
            data = client.execute_query(databricks_query)
            now = datetime.now(timezone.utc)
            versions = client.get_table_versions()
            store.save_snapshot(
                snapshot_key=snapshot_key,
                payload=data,
                source_catalog=settings.databricks_catalog,
                source_table_versions=versions,
                data_freshness=now.isoformat(),
                refreshed_at=now,
            )
            store.update_sync_state(
                warehouse_status="RUNNING",
                last_successful_refresh=now,
                last_error=None,
                data_freshness=now.isoformat(),
                source_table_versions=versions,
            )
            return {
                "data": data,
                "is_stale": False,
                "warehouse_status": "RUNNING",
                "snapshot_status": "LIVE",
                "refreshed_at": now.isoformat(),
                "data_freshness": now.isoformat(),
                "source_table_versions": versions,
            }
        except Exception as exc:
            err_msg = str(exc)
            logger.error("Databricks query failed for %s: %s", snapshot_key, err_msg)
            failed_status = "STOPPED" if wh_status == "STOPPED" else "QUERY_FAILED"
            store.update_sync_state(warehouse_status=failed_status, last_error=err_msg)
            cached = store.get_latest_snapshot(snapshot_key)
            if cached is not None:
                return {
                    "data": cached["payload"],
                    "is_stale": True,
                    "warehouse_status": failed_status,
                    "snapshot_status": "CACHED_SNAPSHOT",
                    "refreshed_at": cached["refreshed_at"],
                    "data_freshness": cached["data_freshness"],
                    "source_table_versions": cached["source_table_versions"],
                    "error": err_msg,
                }
            raise

    # Fallback if no Databricks query supplied for this endpoint
    cached = store.get_latest_snapshot(snapshot_key)
    if cached is not None:
        return {
            "data": cached["payload"],
            "is_stale": wh_status != "RUNNING",
            "warehouse_status": wh_status,
            "snapshot_status": "CACHED_SNAPSHOT",
            "refreshed_at": cached["refreshed_at"],
        }
    return {"data": local_fallback_fn(), "is_stale": False, "warehouse_status": wh_status, "snapshot_status": "LIVE"}
