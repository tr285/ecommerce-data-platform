# Project Audit Report — E-Commerce Intelligence Platform

**Branch:** `feat/ui-ux-redesign` (Production `main` untouched)  
**Audit Date:** 2026-11-30  
**Scope:** Full source-code verification across Frontend, Backend, PostgreSQL, Kafka, Spark/Delta, Databricks, ML/MLOps, Airflow, Docker, CI/CD, and Tests.

---

## 1. Existing Architecture

The repository implements an end-to-end E-Commerce Data Engineering & AI/ML Platform:
- **Ingestion:** Reproducible Python data generator (`src/ingestion/data_generator.py`), PostgreSQL SQLAlchemy ORM + Alembic (`src/db/`, `alembic/`), and Kafka producer/consumer/DLQ (`src/streaming/kafka_*.py`).
- **Processing & Lakehouse:** PySpark Bronze/Silver/Gold pipelines (`src/transformation/`) and Structured Streaming (`src/streaming/kafka_bronze_stream.py`), plus Unity Catalog DDL (`databricks/unity_catalog_medallion.sql`).
- **Quality & Orchestration:** Data quality validator & lineage (`src/quality/`) and 8 Airflow DAGs (`airflow/dags/`).
- **ML & MLOps:** 4 ML pipelines (`src/ml/` — Churn, Fraud/Anomaly, Recommendation, Sales Forecasting) + MLflow registry & PSI drift (`src/mlops/`).
- **Serving & UI:** FastAPI backend (`backend/`) with durable SQLAlchemy snapshot persistence (`backend/snapshot_store.py`) and a 14-page React 19 + Vite + Recharts + Framer Motion dashboard (`frontend/`).

---

## 2. Existing Functionality & 3. Working Components (Verified)

| Component | Verified Status | Evidence |
|---|---|---|
| **Python Environment (`.venv`)** | Working | Python 3.14.6, `pip check` reports `No broken requirements found.` |
| **Data Generation & Quality** | Working | 10,000-order relational dataset generated; `src/quality/validator.py` scored `100.0%` (`35/35` checks). |
| **SQLAlchemy & Upserts** | Working (SQLite) | `tests/test_postgres_loader.py` passed idempotent upsert & watermark tests. |
| **Kafka Schemas, Producer, Consumer, DLQ** | Working (Mocked Broker) | `tests/test_kafka_pipeline.py` (3/3 passed). |
| **PySpark Bronze → Silver → Gold** | Working (Local Parquet) | `tests/test_spark_lakehouse.py` passed (`27.53s`), building all 6 Gold tables. |
| **4 ML Pipelines + MLflow + Drift** | Working | `tests/test_ml_pipelines.py` passed; real artifacts trained in `models/`. |
| **FastAPI + Snapshot Persistence** | Working | `tests/test_backend_api.py` & `tests/test_warehouse_snapshots.py` (all 6 auto-stop scenarios) passed (`12 passed in 10.88s` total for non-Spark suite). |
| **React 19 Frontend** | Working | `npm run lint` (0 errors/warnings) and `npm run build` (`458ms`) passed with Light/Dark themes and 14 pages. |

---

## 4. Incomplete Components (vs. Master Execution Plan)

1. **Live Databricks Workspace Integration (`dataengineering` catalog):**
   - `backend/.env` has `DATABRICKS_SERVER_HOSTNAME`, `DATABRICKS_HTTP_PATH`, and `DATABRICKS_TOKEN` configured, but the live `dataengineering` catalog/schemas/tables (including `silver_payments`) have not yet been inspected or synced from this session.
   - No Databricks Workflows JSON/job definitions exist yet in `databricks/`.
2. **Airflow DAG Coverage:**
   - Currently 8 DAGs exist in `airflow/dags/`; a dedicated standalone `data_quality_validation_dag` (listed as DAG #4 in Phase 10) is embedded inside `ecommerce_ingestion_dag` rather than separate.
3. **Documentation Deliverables:**
   - Missing `SYSTEM_DESIGN.md`, `TROUBLESHOOTING.md`, and `INTERVIEW_PREPARATION.md` (Phase 15).
4. **Frontend Automated Tests:**
   - No Vitest / React Testing Library component tests exist in `frontend/`.
5. **TypeScript & Tailwind CSS:**
   - Frontend uses JSX + modular CSS variables (`App.css`) rather than TypeScript + Tailwind CSS.

---

## 5. Bugs, Errors & Warnings

1. **Deprecation Warnings in Python 3.14 / Pandas 3.1:**
   - `datetime.utcnow()` is used in `src/quality/validator.py`, `src/mlops/registry.py`, `src/mlops/drift.py`, and `src/ingestion/postgres_loader.py` (emits `DeprecationWarning`).
   - `Series.dt.dayofweek` / `Timestamp.dayofweek` in `src/ml/forecasting_pipeline.py` emits `Pandas4Warning`.
   - `TestClient` emits `StarletteDeprecationWarning` for `httpx`.
2. **SQLite ResourceWarning:**
   - `tests/test_postgres_loader.py` leaves an unclosed SQLite connection in GC (`ResourceWarning`).
3. **Legacy Scripts:**
   - `src/ingestion/load_payments.py` and `src/ingestion/payment_producer.py` still contain older hardcoded paths/URLs (`tukaramgore@localhost:5432` and `../../data/raw/payments.csv`).

---

## 6. Dependency Issues

- **PySpark + Pandas 3.1.1:** PySpark 4.2.0 emits `FutureWarning: PySpark does not yet fully support pandas >= 3.0.0`.
- **Delta Lake Offline JARs:** `delta-spark` requires downloading Maven artifacts (`io.delta:delta-spark_4.2_2.13`) on first local Spark run; offline runs fall back to Parquet unless JARs are pre-cached or run on Databricks.
- **Airflow on Python 3.14:** `apache-airflow` is not installed in `.venv` (Python 3.14 is unsupported by Airflow 2.10), so Airflow runs via Docker (`apache/airflow:2.10.3-python3.12`).

---

## 7. Security Risks

- **`API_AUTH_KEY` Optionality:** In `backend/main.py`, `verify_api_key` only enforces `X-API-Key` if `API_AUTH_KEY` is non-empty; if unset in production, `POST /api/ml/models/{model_name}/rollback` is unauthenticated.
- **Local `.env` Files:** `backend/.env` contains live Databricks credentials (gitignored, never committed, but must remain excluded from Docker images and logs).
- **CORS:** `backend/config.py` allows `allow_headers=["*"]` with `allow_credentials=True` for localhost and Vercel origins.

---

## 8. Performance Problems

- **Frontend Bundle:** `formatters-*.js` chunk is `376.79 kB` (Recharts/d3 dependency), though page views are lazy-loaded.
- **8 GB M1 Memory:** Running PostgreSQL, Kafka, Spark, MLflow, and Airflow simultaneously exceeds 8 GB RAM; Docker Compose profiles mitigate this, and Spark is capped at `spark.driver.memory=2g`.
- **1M-Row Generation:** `_generate_orders_and_items` and `_generate_clickstream` hold full DataFrames in memory; 1M-row runs should be chunked if memory-constrained.

---

## 9. Missing Tests

- Live Databricks SQL query test against `dataengineering` (inspecting existing `silver_payments` and `gold_*` tables).
- Live PostgreSQL (`ON CONFLICT DO UPDATE`), Kafka broker, and Airflow `DagBag` integration tests.
- Frontend unit/render tests (Vitest + Testing Library).
- End-to-end Playwright/browser verification of the 14-page UI.

---

## 10. Prioritized Improvement Plan (Awaiting Approval)

1. **Immediate (Low Risk / Stabilization):** Fix `datetime.utcnow()` and `.dayofweek` deprecation warnings, close SQLite test engine cleanly, update legacy `load_payments.py` / `payment_producer.py` to use env config, and require `API_AUTH_KEY` on protected routes in production mode.
2. **Databricks Inspection (Read-Only First):** Inspect existing `dataengineering` catalog, schemas, and `silver_payments` (~10,000 rows) using `backend/.env` without modifying or deleting existing tables.
3. **Databricks & Airflow Alignment:** Add non-destructive Databricks Workflows config, `ml` schema support in Unity Catalog, and standalone `data_quality_validation_dag.py`.
4. **Testing Expansion:** Add frontend Vitest tests and optional live-infra integration test markers (`@pytest.mark.integration`).
5. **Portfolio Documentation:** Add `SYSTEM_DESIGN.md`, `TROUBLESHOOTING.md`, and `INTERVIEW_PREPARATION.md`.
6. **Preview Validation & Release:** Validate preview deployment before any merge to `main`.
