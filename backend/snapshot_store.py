"""Persistent application snapshot and ML prediction storage (PostgreSQL / SQLite)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import Boolean, DateTime, Integer, String, Text, create_engine, desc, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker


class SnapshotBase(DeclarativeBase):
    """Declarative base for persistent snapshot tables."""


class DashboardSnapshot(SnapshotBase):
    __tablename__ = "dashboard_snapshots"

    snapshot_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    snapshot_key: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    source_catalog: Mapped[str] = mapped_column(String(100), nullable=False, default="dataengineering")
    source_table_versions_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    data_freshness: Mapped[str] = mapped_column(String(100), nullable=False, default="unknown")
    refreshed_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    is_valid: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class WarehouseSyncState(SnapshotBase):
    __tablename__ = "warehouse_sync_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    warehouse_status: Mapped[str] = mapped_column(String(40), nullable=False, default="UNKNOWN")
    last_successful_refresh: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    data_freshness: Mapped[str] = mapped_column(String(100), nullable=False, default="unknown")
    source_table_versions_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )


class MlPredictionRecord(SnapshotBase):
    __tablename__ = "ml_prediction_records"

    record_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    prediction_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    input_json: Mapped[str] = mapped_column(Text, nullable=False)
    output_json: Mapped[str] = mapped_column(Text, nullable=False)
    model_version: Mapped[str] = mapped_column(String(50), nullable=False, default="v1")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )


class SnapshotStore:
    """Durable disk/database-backed store for Gold analytics snapshots and ML outputs."""

    def __init__(self, database_url: str) -> None:
        self.database_url = database_url
        if database_url.startswith("sqlite:///"):
            db_file = Path(database_url.replace("sqlite:///", "", 1))
            db_file.parent.mkdir(parents=True, exist_ok=True)
        self.engine: Engine = create_engine(database_url, future=True)
        SnapshotBase.metadata.create_all(bind=self.engine)
        self._Session = sessionmaker(bind=self.engine, autoflush=False, autocommit=False)

    def save_snapshot(
        self,
        snapshot_key: str,
        payload: Any,
        source_catalog: str = "dataengineering",
        source_table_versions: dict[str, Any] | None = None,
        data_freshness: str | None = None,
        refreshed_at: datetime | None = None,
    ) -> dict[str, Any]:
        ts = refreshed_at or datetime.now(timezone.utc)
        freshness = data_freshness or ts.isoformat()
        versions_json = json.dumps(source_table_versions or {})
        payload_str = json.dumps(payload, default=str)

        with self._Session() as session:
            snap = DashboardSnapshot(
                snapshot_key=snapshot_key,
                payload_json=payload_str,
                source_catalog=source_catalog,
                source_table_versions_json=versions_json,
                data_freshness=freshness,
                refreshed_at=ts,
                is_valid=True,
            )
            session.add(snap)
            session.commit()
            session.refresh(snap)
            return {
                "snapshot_id": snap.snapshot_id,
                "snapshot_key": snap.snapshot_key,
                "refreshed_at": snap.refreshed_at.isoformat(),
                "data_freshness": snap.data_freshness,
                "source_table_versions": source_table_versions or {},
            }

    def get_latest_snapshot(self, snapshot_key: str) -> dict[str, Any] | None:
        with self._Session() as session:
            stmt = (
                select(DashboardSnapshot)
                .where(
                    DashboardSnapshot.snapshot_key == snapshot_key,
                    DashboardSnapshot.is_valid.is_(True),
                )
                .order_by(desc(DashboardSnapshot.snapshot_id))
                .limit(1)
            )
            snap = session.scalar(stmt)
            if snap is None:
                return None
            return {
                "snapshot_id": snap.snapshot_id,
                "snapshot_key": snap.snapshot_key,
                "payload": json.loads(snap.payload_json),
                "source_catalog": snap.source_catalog,
                "source_table_versions": json.loads(snap.source_table_versions_json),
                "data_freshness": snap.data_freshness,
                "refreshed_at": snap.refreshed_at.isoformat(),
            }

    def update_sync_state(
        self,
        warehouse_status: str,
        last_successful_refresh: datetime | None = None,
        last_error: str | None = None,
        data_freshness: str | None = None,
        source_table_versions: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        with self._Session() as session:
            state = session.get(WarehouseSyncState, 1)
            if state is None:
                state = WarehouseSyncState(id=1)
                session.add(state)
            state.warehouse_status = warehouse_status
            if last_successful_refresh is not None:
                state.last_successful_refresh = last_successful_refresh
            state.last_error = last_error
            if data_freshness is not None:
                state.data_freshness = data_freshness
            if source_table_versions is not None:
                state.source_table_versions_json = json.dumps(source_table_versions)
            state.updated_at = now
            session.commit()
            return self.get_sync_state()

    def get_sync_state(self) -> dict[str, Any]:
        with self._Session() as session:
            state = session.get(WarehouseSyncState, 1)
            if state is None:
                return {
                    "warehouse_status": "UNKNOWN",
                    "last_successful_refresh": None,
                    "last_error": None,
                    "data_freshness": "unknown",
                    "source_table_versions": {},
                }
            return {
                "warehouse_status": state.warehouse_status,
                "last_successful_refresh": (
                    state.last_successful_refresh.isoformat()
                    if state.last_successful_refresh
                    else None
                ),
                "last_error": state.last_error,
                "data_freshness": state.data_freshness,
                "source_table_versions": json.loads(state.source_table_versions_json),
            }

    def save_ml_prediction(
        self,
        prediction_type: str,
        input_payload: dict[str, Any],
        output_payload: dict[str, Any],
        model_version: str = "production",
    ) -> None:
        with self._Session() as session:
            rec = MlPredictionRecord(
                prediction_type=prediction_type,
                input_json=json.dumps(input_payload, default=str),
                output_json=json.dumps(output_payload, default=str),
                model_version=model_version,
            )
            session.add(rec)
            session.commit()

    def get_ml_predictions(self, prediction_type: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
        with self._Session() as session:
            stmt = select(MlPredictionRecord).order_by(desc(MlPredictionRecord.record_id)).limit(limit)
            if prediction_type:
                stmt = (
                    select(MlPredictionRecord)
                    .where(MlPredictionRecord.prediction_type == prediction_type)
                    .order_by(desc(MlPredictionRecord.record_id))
                    .limit(limit)
                )
            rows = session.scalars(stmt).all()
            return [
                {
                    "record_id": r.record_id,
                    "prediction_type": r.prediction_type,
                    "input": json.loads(r.input_json),
                    "output": json.loads(r.output_json),
                    "model_version": r.model_version,
                    "created_at": r.created_at.isoformat(),
                }
                for r in rows
            ]

    def dispose(self) -> None:
        """Dispose the underlying SQLAlchemy engine (used for DB restart testing/cleanup)."""
        self.engine.dispose()
