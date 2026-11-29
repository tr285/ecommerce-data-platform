# Testing & Verification Guide

## Running Automated Tests
```bash
./.venv/bin/pytest -v --cov=src --cov=backend --cov-report=term-missing
```

## Frontend Checks
```bash
cd frontend
npm run lint
npm run build
```

## Infrastructure Notes
- `tests/test_postgres_loader.py` verifies idempotent upserts and incremental watermarks against SQLite; PostgreSQL-specific `ON CONFLICT DO UPDATE` is exercised when `DATABASE_URL` points to a running PostgreSQL instance.
- `tests/test_kafka_pipeline.py` validates schemas, retries, idempotency, and DLQ routing using mocked broker clients when no live Kafka broker is running on `localhost:9094`.
- `tests/test_spark_lakehouse.py` runs real local PySpark Bronze -> Silver -> Gold transformations (Parquet fallback when Delta Lake Maven JARs are not cached offline; Delta Lake `MERGE` when `ENABLE_DELTA_LAKE=true` and JARs are available).
