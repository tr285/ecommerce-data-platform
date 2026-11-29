"""Data access service supporting Databricks SQL, PostgreSQL, and local Lakehouse/CSV."""

from __future__ import annotations

import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pandas as pd

from backend.config import settings
from backend.databricks_client import (
    get_databricks_client,
    get_snapshot_store,
    query_with_snapshot_fallback,
)


def make_json_safe(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if pd.isna(value):
        return None
    return value


def _read_local_df(entity: str) -> pd.DataFrame:
    csv_path = settings.data_dir / f"{entity}.csv"
    if not csv_path.exists():
        return pd.DataFrame()
    return pd.read_csv(csv_path)


def _execute_databricks(query: str) -> list[dict[str, Any]]:
    from databricks import sql  # type: ignore

    connection = None
    try:
        connection = sql.connect(
            server_hostname=settings.databricks_hostname,
            http_path=settings.databricks_http_path,
            access_token=settings.databricks_token,
        )
        with connection.cursor() as cursor:
            cursor.execute(query)
            if cursor.description is None:
                return []
            cols = [c[0] for c in cursor.description]
            return [
                {col: make_json_safe(val) for col, val in zip(cols, row)}
                for row in cursor.fetchall()
            ]
    finally:
        if connection:
            connection.close()


def _local_payment_summary() -> list[dict[str, Any]]:
    df = _read_local_df("payments")
    if df.empty:
        return [
            {
                "total_payments": 0,
                "total_payment_amount": 0.0,
                "successful_payments": 0,
                "failed_payments": 0,
                "pending_payments": 0,
                "successful_payment_amount": 0.0,
                "failed_payment_amount": 0.0,
                "success_rate_percentage": 0.0,
            }
        ]

    total = int(len(df))
    succ = df[df["payment_status"] == "SUCCESS"]
    fail = df[df["payment_status"] == "FAILED"]
    pend = df[df["payment_status"] == "PENDING"]
    return [
        {
            "total_payments": total,
            "total_payment_amount": round(float(df["payment_amount"].sum()), 2),
            "successful_payments": int(len(succ)),
            "failed_payments": int(len(fail)),
            "pending_payments": int(len(pend)),
            "successful_payment_amount": round(float(succ["payment_amount"].sum()), 2),
            "failed_payment_amount": round(float(fail["payment_amount"].sum()), 2),
            "success_rate_percentage": round((len(succ) / total) * 100.0, 2) if total else 0.0,
        }
    ]


def get_payment_summary(wake_warehouse: bool = False) -> list[dict[str, Any]]:
    cat = settings.databricks_catalog
    sch = settings.databricks_schema
    query = f"""
        SELECT
            SUM(total_payments) AS total_payments,
            ROUND(SUM(total_payment_amount), 2) AS total_payment_amount,
            SUM(successful_payments) AS successful_payments,
            SUM(failed_payments) AS failed_payments,
            SUM(pending_payments) AS pending_payments,
            ROUND(SUM(CASE WHEN total_payments > 0 THEN (successful_payments * 1.0 / total_payments) * total_payment_amount ELSE 0 END), 2) AS successful_payment_amount,
            ROUND(SUM(CASE WHEN total_payments > 0 THEN (failed_payments * 1.0 / total_payments) * total_payment_amount ELSE 0 END), 2) AS failed_payment_amount,
            ROUND((SUM(successful_payments) * 100.0) / NULLIF(SUM(total_payments), 0), 2) AS success_rate_percentage
        FROM {cat}.{sch}.gold_payment_analytics
    """
    res = query_with_snapshot_fallback(
        snapshot_key="summary",
        databricks_query=query,
        local_fallback_fn=_local_payment_summary,
        wake_warehouse=wake_warehouse,
    )
    return res["data"]


def _local_payment_methods() -> list[dict[str, Any]]:
    df = _read_local_df("payments")
    if df.empty:
        return []

    rows = []
    for method, grp in df.groupby("payment_method"):
        total = int(len(grp))
        succ = int((grp["payment_status"] == "SUCCESS").sum())
        rows.append(
            {
                "payment_method": str(method),
                "total_payments": total,
                "total_payment_amount": round(float(grp["payment_amount"].sum()), 2),
                "successful_payments": succ,
                "success_rate_percentage": round((succ / total) * 100.0, 2) if total else 0.0,
            }
        )
    return sorted(rows, key=lambda r: r["total_payment_amount"], reverse=True)


def get_payment_methods(wake_warehouse: bool = False) -> list[dict[str, Any]]:
    cat = settings.databricks_catalog
    sch = settings.databricks_schema
    query = f"""
        SELECT payment_method, total_payments, total_payment_amount,
               successful_payments, success_rate_percentage
        FROM {cat}.{sch}.gold_payment_analytics
        ORDER BY total_payment_amount DESC
    """
    res = query_with_snapshot_fallback(
        snapshot_key="payment_methods",
        databricks_query=query,
        local_fallback_fn=_local_payment_methods,
        wake_warehouse=wake_warehouse,
    )
    return res["data"]


def _local_daily_payments() -> list[dict[str, Any]]:
    df = _read_local_df("payments")
    if df.empty:
        return []

    df["payment_date"] = pd.to_datetime(df["payment_timestamp"]).dt.strftime("%Y-%m-%d")
    rows = []
    for dt, grp in df.groupby("payment_date"):
        total = int(len(grp))
        succ = int((grp["payment_status"] == "SUCCESS").sum())
        rows.append(
            {
                "payment_date": str(dt),
                "total_payments": total,
                "total_payment_amount": round(float(grp["payment_amount"].sum()), 2),
                "successful_payments": succ,
                "success_rate_percentage": round((succ / total) * 100.0, 2) if total else 0.0,
            }
        )
    return sorted(rows, key=lambda r: r["payment_date"])


def get_daily_payments(wake_warehouse: bool = False) -> list[dict[str, Any]]:
    cat = settings.databricks_catalog
    sch = settings.databricks_schema
    query = f"""
        SELECT order_date_day AS payment_date,
               total_orders AS total_payments,
               total_revenue AS total_payment_amount,
               completed_orders AS successful_payments,
               ROUND((completed_orders * 100.0) / NULLIF(total_orders, 0), 2) AS success_rate_percentage
        FROM {cat}.{sch}.gold_daily_revenue
        ORDER BY order_date_day
    """
    res = query_with_snapshot_fallback(
        snapshot_key="daily_payments",
        databricks_query=query,
        local_fallback_fn=_local_daily_payments,
        wake_warehouse=wake_warehouse,
    )
    return res["data"]


def get_sales_analytics(start_date: str | None = None, end_date: str | None = None) -> dict[str, Any]:
    orders = _read_local_df("orders")
    items = _read_local_df("order_items")
    products = _read_local_df("products")
    if orders.empty:
        return {"kpis": {}, "daily_revenue": [], "by_category": [], "by_status": []}

    orders["order_day"] = pd.to_datetime(orders["order_date"]).dt.strftime("%Y-%m-%d")
    if start_date:
        orders = orders[orders["order_day"] >= start_date]
    if end_date:
        orders = orders[orders["order_day"] <= end_date]

    total_orders = int(len(orders))
    total_revenue = round(float(orders["total_amount"].sum()), 2)
    avg_order_value = round(float(orders["total_amount"].mean()), 2) if total_orders else 0.0
    active_customers = int(orders["customer_id"].nunique())

    daily = (
        orders.groupby("order_day")
        .agg(total_orders=("order_id", "count"), total_revenue=("total_amount", "sum"))
        .reset_index()
        .sort_values("order_day")
    )
    daily["total_revenue"] = daily["total_revenue"].round(2)

    by_status = (
        orders.groupby("status")
        .agg(total_orders=("order_id", "count"), total_revenue=("total_amount", "sum"))
        .reset_index()
    )
    by_status["total_revenue"] = by_status["total_revenue"].round(2)

    by_category = []
    if not items.empty and not products.empty:
        merged = orders[["order_id"]].merge(items, on="order_id").merge(
            products[["product_id", "category"]], on="product_id"
        )
        merged["net_rev"] = merged["quantity"] * merged["unit_price"] - merged["discount_amount"]
        cat_df = (
            merged.groupby("category")
            .agg(units_sold=("quantity", "sum"), revenue=("net_rev", "sum"))
            .reset_index()
        )
        cat_df["revenue"] = cat_df["revenue"].round(2)
        by_category = cat_df.to_dict("records")

    return {
        "kpis": {
            "total_revenue": total_revenue,
            "total_orders": total_orders,
            "active_customers": active_customers,
            "avg_order_value": avg_order_value,
        },
        "daily_revenue": daily.to_dict("records"),
        "by_category": by_category,
        "by_status": by_status.to_dict("records"),
    }


def get_paginated_customers(
    page: int = 1, page_size: int = 20, search: str = "", segment: str = ""
) -> dict[str, Any]:
    customers = _read_local_df("customers")
    orders = _read_local_df("orders")
    if customers.empty:
        return {"total": 0, "page": page, "page_size": page_size, "items": [], "segments": []}

    if not orders.empty:
        agg = orders.groupby("customer_id").agg(
            total_orders=("order_id", "count"),
            total_spending=("total_amount", "sum"),
        )
        customers = customers.merge(agg, on="customer_id", how="left").fillna(
            {"total_orders": 0, "total_spending": 0.0}
        )
    else:
        customers["total_orders"] = 0
        customers["total_spending"] = 0.0

    segments = (
        customers.groupby("segment")
        .agg(count=("customer_id", "count"), avg_spend=("total_spending", "mean"))
        .reset_index()
    )
    segments["avg_spend"] = segments["avg_spend"].round(2)

    if segment:
        customers = customers[customers["segment"] == segment]
    if search:
        q = search.lower()
        mask = (
            customers["first_name"].str.lower().str.contains(q, na=False)
            | customers["last_name"].str.lower().str.contains(q, na=False)
            | customers["email"].str.lower().str.contains(q, na=False)
        )
        customers = customers[mask]

    total = int(len(customers))
    start = (page - 1) * page_size
    page_df = customers.iloc[start : start + page_size].copy()
    page_df["total_spending"] = page_df["total_spending"].round(2)
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": page_df.to_dict("records"),
        "segments": segments.to_dict("records"),
    }


def get_paginated_products(
    page: int = 1, page_size: int = 20, search: str = "", category: str = ""
) -> dict[str, Any]:
    products = _read_local_df("products")
    items = _read_local_df("order_items")
    reviews = _read_local_df("reviews")
    if products.empty:
        return {"total": 0, "page": page, "page_size": page_size, "items": []}

    if not items.empty:
        sales = items.groupby("product_id").agg(
            units_sold=("quantity", "sum"),
            revenue=("unit_price", "sum"),
        )
        products = products.merge(sales, on="product_id", how="left").fillna(
            {"units_sold": 0, "revenue": 0.0}
        )
    if not reviews.empty:
        rev = reviews.groupby("product_id").agg(
            avg_rating=("rating", "mean"), review_count=("review_id", "count")
        )
        products = products.merge(rev, on="product_id", how="left").fillna(
            {"avg_rating": 0.0, "review_count": 0}
        )

    if category:
        products = products[products["category"] == category]
    if search:
        q = search.lower()
        products = products[products["product_name"].str.lower().str.contains(q, na=False)]

    total = int(len(products))
    start = (page - 1) * page_size
    page_df = products.iloc[start : start + page_size].copy()
    for col in ["revenue", "avg_rating"]:
        if col in page_df.columns:
            page_df[col] = page_df[col].round(2)
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": page_df.to_dict("records"),
    }


def get_paginated_orders(
    page: int = 1, page_size: int = 20, status: str = ""
) -> dict[str, Any]:
    orders = _read_local_df("orders")
    if orders.empty:
        return {"total": 0, "page": page, "page_size": page_size, "items": []}
    if status:
        orders = orders[orders["status"] == status]
    orders = orders.sort_values("order_id", ascending=False)
    total = int(len(orders))
    start = (page - 1) * page_size
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": orders.iloc[start : start + page_size].to_dict("records"),
    }


def get_paginated_payments(
    page: int = 1, page_size: int = 20, method: str = "", status: str = ""
) -> dict[str, Any]:
    payments = _read_local_df("payments")
    if payments.empty:
        return {"total": 0, "page": page, "page_size": page_size, "items": []}
    if method:
        payments = payments[payments["payment_method"] == method]
    if status:
        payments = payments[payments["payment_status"] == status]
    payments = payments.sort_values("payment_id", ascending=False)
    total = int(len(payments))
    start = (page - 1) * page_size
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": payments.iloc[start : start + page_size].to_dict("records"),
    }


def get_recent_events(limit: int = 25) -> list[dict[str, Any]]:
    clickstream = _read_local_df("clickstream")
    if clickstream.empty:
        return []
    recent = clickstream.sort_values("event_timestamp", ascending=False).head(limit)
    return recent.to_dict("records")


def get_pipeline_status() -> dict[str, Any]:
    dq_report = None
    if settings.dq_report_path.exists():
        dq_report = json.loads(settings.dq_report_path.read_text())

    raw_counts = {}
    for entity in [
        "customers",
        "products",
        "orders",
        "order_items",
        "payments",
        "inventory",
        "reviews",
        "clickstream",
    ]:
        p = settings.data_dir / f"{entity}.csv"
        raw_counts[entity] = int(sum(1 for _ in p.open()) - 1) if p.exists() else 0

    gold_tables = []
    if settings.gold_dir.exists():
        gold_tables = [d.name for d in settings.gold_dir.iterdir() if d.is_dir()]

    return {
        "raw_table_counts": raw_counts,
        "gold_tables": sorted(gold_tables),
        "data_quality": dq_report,
    }


def get_warehouse_status_summary() -> dict[str, Any]:
    """Return current warehouse status, snapshot freshness, and stale indicator."""
    client = get_databricks_client()
    store = get_snapshot_store()
    live_status = client.get_warehouse_status()
    sync_state = store.get_sync_state()
    latest_snap = store.get_latest_snapshot("summary")

    effective_status = (
        "QUERY_FAILED"
        if sync_state.get("warehouse_status") == "QUERY_FAILED" and sync_state.get("last_error")
        else live_status
    )
    is_stale = effective_status not in {"RUNNING", "LOCAL_MODE"}
    snapshot_status = (
        "LIVE"
        if not is_stale and latest_snap is not None
        else "CACHED_SNAPSHOT"
        if latest_snap is not None
        else "NO_SNAPSHOT"
    )

    return {
        "warehouse_status": effective_status,
        "is_stale": is_stale,
        "snapshot_status": snapshot_status,
        "last_successful_refresh": sync_state.get("last_successful_refresh"),
        "data_freshness": sync_state.get("data_freshness"),
        "source_table_versions": sync_state.get("source_table_versions", {}),
        "last_error": sync_state.get("last_error"),
    }


def refresh_all_snapshots() -> dict[str, Any]:
    """Trigger warehouse wake-up (if needed) and synchronize all Gold snapshots."""
    summary = get_payment_summary(wake_warehouse=True)
    methods = get_payment_methods(wake_warehouse=True)
    daily = get_daily_payments(wake_warehouse=True)
    sales = get_sales_analytics()
    get_snapshot_store().save_snapshot(
        snapshot_key="sales",
        payload=sales,
        source_catalog=settings.databricks_catalog if settings.use_databricks else "local",
    )
    status = get_warehouse_status_summary()
    return {
        "status": status,
        "refreshed_keys": ["summary", "payment_methods", "daily_payments", "sales"],
        "summary_count": len(summary),
        "methods_count": len(methods),
        "daily_count": len(daily),
    }
