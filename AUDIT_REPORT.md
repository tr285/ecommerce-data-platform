# Repository Audit Report — Phase 1

**Date:** 2026-11-30  
**Repository:** `ecommerce-data-platform`  
**Audit Scope:** Full inspection of all source files, dependencies, schemas, and runtime environment.

---

## 1. Existing Working Components

1. **FastAPI Backend (`backend/main.py`)**
   - Working FastAPI v1.0.0 app querying Databricks Gold Delta tables (`main.ecommerce.gold_payment_summary`, `gold_payment_method`, `gold_daily_payments`) via `databricks-sql-connector`.
   - Endpoints: `/`, `/health`, `/api/summary`, `/api/payment-methods`, `/api/daily-payments`.
   - CORS configured for local Vite dev servers and Vercel deployment.
2. **React Frontend (`frontend/`)**
   - React 19 + Vite 8 + Recharts 3 dashboard (`frontend/src/App.jsx`).
   - Verified `npm run lint` and `npm run build` pass cleanly with zero errors.
3. **Spark Prototype (`spark/`)**
   - `spark/bronze/payment_stream.py`: Kafka Structured Streaming reader (`payments` topic on `localhost:9094`) writing Parquet with checkpointing.
   - `spark/silver/payment_silver.py`: Batch PySpark cleaning (`payment_method`, `payment_status`, timestamp cast, null filtering).
   - `spark/gold/payment_gold.py`: Batch PySpark aggregation into `spark/gold/payment_summary`.
4. **Data Generation & Ingestion (`src/ingestion/`)**
   - `generate_data.py`: Generates `customers.csv` (1,000), `products.csv` (200), `orders.csv` (10,000), `order_items.csv` (10,000).
   - `generate_payments.py`, `load_to_postgres.py`, `load_payments.py`, `payment_producer.py`.

---

## 2. Bugs, Inconsistencies & Technical Debt

| Area | Finding | Severity |
|---|---|---|
| **Data Generation** | `generate_payments.py` reads `data/raw/orders.csv` expecting `order_amount` and `order_timestamp`, but `generate_data.py` writes `total_amount` and `order_date`. Two incompatible CSV sets exist in `data/raw/` vs `src/ingestion/data/raw/`. | High |
| **Data Coverage** | Missing `inventory.csv`, `reviews.csv`, and `clickstream.csv` generators. No CLI size flags (`10k`, `100k`, `1M`), no reproducible seed, no controlled data-quality error injection. | High |
| **PostgreSQL** | Hardcoded local DB URL (`tukaramgore@localhost:5432`), `if_exists="append"` causes duplicates on re-runs, no SQLAlchemy ORM models, no constraints/indexes, no Alembic migrations, no pooling. | High |
| **Kafka** | Only `payments` topic producer exists (`payment_producer.py`). Missing `ecommerce.*` topics, consumers, schema validation, DLQ, retries, and idempotency. | High |
| **Spark / Lakehouse** | Writes Parquet instead of Delta Lake; only processes `payments`; Silver overwrites instead of incremental `MERGE`; missing 6 required Gold tables. | High |
| **Backend** | Fails at import time if Databricks env vars are absent; no local/PostgreSQL/Lakehouse fallback; no auth, ML endpoints, or full e-commerce data endpoints. | Medium |
| **Frontend** | Single-page JSX app covering only payment metrics; missing 12-page analytics, ML, real-time, and pipeline monitoring views. | Medium |
| **Empty Modules** | `airflow/dags/`, `docker/`, `kafka/`, `sql/`, `src/quality/`, `src/streaming/`, `src/transformation/`, `tests/` are empty. | High |
| **ML / MLOps / CI** | No ML pipelines, no MLflow, no pytest suite, no Docker Compose, no GitHub Actions. | High |

---

## 3. Prioritized Implementation Plan

1. **Phase 2 — Data Generation & PostgreSQL:** Unified reproducible generator (`customers`, `products`, `orders`, `order_items`, `payments`, `inventory`, `reviews`, `clickstream`), SQLAlchemy ORM + Alembic migrations, idempotent upsert loader, SQL DDL.
2. **Phase 3 — Kafka Ingestion:** Topic schemas, producers, consumer groups, retries, DLQ, idempotent deduplication.
3. **Phase 4 & 5 — Spark & Delta Lakehouse:** Bronze/Silver/Gold PySpark batch + Structured Streaming, Delta Lake (with local fallback + Databricks compatibility), 6 Gold analytical tables, partitioning, MERGE, checkpointing.
4. **Phase 6 — Data Quality & Governance:** Schema, null, duplicate, referential integrity, business rule, freshness checks, quality score, quarantine/rejected records, lineage.
5. **Phase 7 — Airflow Orchestration:** 8 production-style DAGs calling real Python modules.
6. **Phase 8 & 9 — ML Pipelines & MLflow:** Churn, Fraud/Anomaly, Recommendation, Sales Forecasting + MLflow tracking, registry, promotion/rollback, drift monitoring.
7. **Phase 10 — FastAPI Backend:** Preserve Databricks compatibility while adding PostgreSQL/Lakehouse data APIs, ML inference & monitoring APIs, auth, Pydantic validation.
8. **Phase 11 — React Dashboard:** Preserve existing UI style/build while expanding to 12 interactive pages connected to real API endpoints.
9. **Phase 12, 13, 14 — Docker, CI/CD, Testing & Docs:** Lightweight 8GB-friendly Docker Compose, GitHub Actions, pytest suite, full documentation set.
