"""Idempotent and incremental PostgreSQL loader with watermark tracking."""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
from typing import Type

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from src.db.models import (
    Base,
    ClickstreamEvent,
    Customer,
    Inventory,
    Order,
    OrderItem,
    Payment,
    PipelineWatermark,
    Product,
    Review,
)
from src.db.session import create_db_engine, get_db_session, init_db

DEFAULT_DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"

TABLE_LOAD_ORDER: list[tuple[str, str, Type[Base], str, list[str]]] = [
    ("customers.csv", "customers", Customer, "customer_id", ["created_at"]),
    ("products.csv", "products", Product, "product_id", ["created_at"]),
    ("orders.csv", "orders", Order, "order_id", ["order_date"]),
    ("order_items.csv", "order_items", OrderItem, "order_item_id", []),
    ("payments.csv", "payments", Payment, "payment_id", ["payment_timestamp"]),
    ("inventory.csv", "inventory", Inventory, "inventory_id", ["last_restocked_at", "updated_at"]),
    ("reviews.csv", "reviews", Review, "review_id", ["review_timestamp"]),
    ("clickstream.csv", "clickstream", ClickstreamEvent, "event_id", ["event_timestamp"]),
]


def _upsert_batch(
    session: Session,
    dialect_name: str,
    model: Type[Base],
    pk_col: str,
    records: list[dict],
) -> int:
    if not records:
        return 0

    table = model.__table__
    if dialect_name == "postgresql":
        stmt = pg_insert(table).values(records)
        update_cols = {
            c.name: getattr(stmt.excluded, c.name)
            for c in table.columns
            if c.name != pk_col
        }
        stmt = stmt.on_conflict_do_update(index_elements=[pk_col], set_=update_cols)
        session.execute(stmt)
    elif dialect_name == "sqlite":
        stmt = sqlite_insert(table).values(records)
        update_cols = {
            c.name: getattr(stmt.excluded, c.name)
            for c in table.columns
            if c.name != pk_col
        }
        stmt = stmt.on_conflict_do_update(index_elements=[pk_col], set_=update_cols)
        session.execute(stmt)
    else:
        for rec in records:
            session.merge(model(**rec))

    return len(records)


def _get_watermark(session: Session, table_name: str) -> int:
    row = session.get(PipelineWatermark, table_name)
    return int(row.last_loaded_id) if row else 0


def _set_watermark(session: Session, table_name: str, max_id: int) -> None:
    row = session.get(PipelineWatermark, table_name)
    now = datetime.utcnow()
    if row is None:
        session.add(
            PipelineWatermark(
                table_name=table_name,
                last_loaded_id=max_id,
                last_loaded_timestamp=now,
                updated_at=now,
            )
        )
    else:
        row.last_loaded_id = max(row.last_loaded_id, max_id)
        row.last_loaded_timestamp = now
        row.updated_at = now


def load_csv_idempotent(
    csv_path: Path,
    table_name: str,
    model: Type[Base],
    pk_col: str,
    ts_cols: list[str],
    engine: Engine,
    incremental: bool = False,
    batch_size: int = 1000,
) -> int:
    """Load a CSV into a database table idempotently using upserts."""
    if not csv_path.exists():
        raise FileNotFoundError(f"Missing CSV file: {csv_path}")

    df = pd.read_csv(csv_path)
    if df.empty:
        return 0

    # Deduplicate by primary key within the file before loading
    df = df.dropna(subset=[pk_col]).drop_duplicates(subset=[pk_col], keep="last")

    for col in ts_cols:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col])

    dialect_name = engine.dialect.name
    total_loaded = 0

    with get_db_session(engine) as session:
        if incremental:
            last_id = _get_watermark(session, table_name)
            df = df[df[pk_col] > last_id]
            if df.empty:
                return 0

        # Convert timestamps to Python datetime for DBAPI compatibility
        for col in ts_cols:
            if col in df.columns:
                df[col] = df[col].dt.to_pydatetime()

        records = df.to_dict(orient="records")
        for start in range(0, len(records), batch_size):
            chunk = records[start : start + batch_size]
            total_loaded += _upsert_batch(session, dialect_name, model, pk_col, chunk)

        max_id = int(df[pk_col].max())
        _set_watermark(session, table_name, max_id)

    return total_loaded


def load_all_tables(
    data_dir: Path | str = DEFAULT_DATA_DIR,
    database_url: str | None = None,
    incremental: bool = False,
    batch_size: int = 1000,
) -> dict[str, int]:
    """Initialize schema and load all 8 e-commerce tables in FK order."""
    dir_path = Path(data_dir)
    engine = create_db_engine(database_url)
    init_db(engine)

    results: dict[str, int] = {}
    for file_name, table_name, model, pk_col, ts_cols in TABLE_LOAD_ORDER:
        csv_path = dir_path / file_name
        if not csv_path.exists():
            continue
        count = load_csv_idempotent(
            csv_path=csv_path,
            table_name=table_name,
            model=model,
            pk_col=pk_col,
            ts_cols=ts_cols,
            engine=engine,
            incremental=incremental,
            batch_size=batch_size,
        )
        results[table_name] = count
    return results


def get_table_row_counts(database_url: str | None = None) -> dict[str, int]:
    """Return current row counts for all 8 tables."""
    engine = create_db_engine(database_url)
    counts: dict[str, int] = {}
    with get_db_session(engine) as session:
        for _, table_name, model, _, _ in TABLE_LOAD_ORDER:
            counts[table_name] = int(
                session.scalar(select(func.count()).select_from(model)) or 0
            )
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Idempotently load CSVs into PostgreSQL.")
    parser.add_argument("--data-dir", type=str, default=str(DEFAULT_DATA_DIR))
    parser.add_argument("--incremental", action="store_true")
    parser.add_argument("--batch-size", type=int, default=1000)
    args = parser.parse_args()

    loaded = load_all_tables(
        data_dir=args.data_dir,
        incremental=args.incremental,
        batch_size=args.batch_size,
    )
    print("Database load completed:")
    for tbl, cnt in loaded.items():
        print(f"  - {tbl}: {cnt:,} rows processed")
