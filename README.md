# AI-Powered E-Commerce Data Engineering & MLOps Platform

An end-to-end, production-style Data Engineering, Lakehouse, Machine Learning, and Full-Stack Analytics platform built with **Python, PostgreSQL, Apache Kafka, Apache Spark, Delta Lake, Apache Airflow, MLflow, FastAPI, React, Docker, and GitHub Actions**.

## Architecture

```text
Data Sources (8 Relational Entities)
       ↓
PostgreSQL (SQLAlchemy + Alembic)  &  Apache Kafka (ecommerce.* topics + DLQ)
       ↓
Apache Spark (Batch + Structured Streaming)
       ↓
Medallion Lakehouse: Bronze → Silver (Cleaned, Deduplicated, RI) → Gold (6 Analytical Tables)
       ↓
Data Quality & Governance (Validation Rules, Quality Score, Quarantine, Lineage)
       ↓
ML Pipelines (Churn, Fraud/Anomaly, Recommendations, Sales Forecasting) + MLflow Registry & Drift
       ↓
FastAPI Backend (Data + ML + MLOps APIs) → React 19 Interactive Dashboard (12 Pages)
```

## Key Capabilities

- **Relational Data Generation (`src/ingestion/data_generator.py`)**: Reproducible generator for `customers`, `products`, `orders`, `order_items`, `payments`, `inventory`, `reviews`, and `clickstream` supporting `10k`, `100k`, and `1m` scales.
- **PostgreSQL & Alembic (`src/db/`, `sql/schema.sql`, `alembic/`)**: Normalized relational schema, constraints, indexes, connection pooling, idempotent upserts, and watermark-based incremental loading.
- **Apache Kafka (`src/streaming/kafka_schemas.py`, `kafka_producer.py`, `kafka_consumer.py`)**: Pydantic event schemas for `ecommerce.{customers,orders,payments,products,clickstream}`, retry backoff, consumer group offset management, idempotent deduplication, and Dead-Letter Queue (`ecommerce.dlq`).
- **Spark & Medallion Lakehouse (`src/transformation/`, `src/streaming/kafka_bronze_stream.py`)**: PySpark Bronze/Silver/Gold pipelines producing 6 Gold tables (`gold_sales_summary`, `gold_customer_analytics`, `gold_product_performance`, `gold_payment_analytics`, `gold_inventory_analytics`, `gold_daily_revenue`) with Delta Lake `MERGE` support and local Parquet fallback.
- **Data Quality & Lineage (`src/quality/`)**: Schema, null, duplicate, referential integrity, business-rule, and freshness checks with automated quarantine and quality scoring.
- **Airflow Orchestration (`airflow/dags/`)**: 8 independent DAGs for ingestion, Bronze→Silver, Silver→Gold, 4 ML training pipelines, and drift monitoring.
- **Machine Learning & MLOps (`src/ml/`, `src/mlops/`)**:
  1. **Customer Churn Prediction**: Leak-free 90-day temporal split comparing Logistic Regression, Random Forest, and XGBoost.
  2. **Payment Anomaly Detection**: Unsupervised Isolation Forest + Local Outlier Factor consensus scoring.
  3. **Product Recommendations**: Hybrid TruncatedSVD collaborative filtering + content-based similarity + cold-start fallback (`Precision@K`, `Recall@K`, `NDCG@K`).
  4. **Sales Forecasting**: Chronological Moving Average, ARIMA, and Random Forest lag-feature forecasting (`MAE`, `RMSE`, `MAPE`).
  - **MLflow & Model Registry**: Experiment tracking, dataset versioning, promotion guards, rollback, and PSI drift monitoring.
- **FastAPI Backend (`backend/`)**: REST APIs for Data, ML inference, and MLOps monitoring, preserving Databricks SQL compatibility with automatic local fallback.
- **React Dashboard (`frontend/`)**: 12-page interactive analytics, real-time events, ML inference, and pipeline monitoring UI.

## Quickstart

See [DEPLOYMENT.md](DEPLOYMENT.md), [ARCHITECTURE.md](ARCHITECTURE.md), [API_DOCUMENTATION.md](API_DOCUMENTATION.md), [ML_DOCUMENTATION.md](ML_DOCUMENTATION.md), and [TESTING.md](TESTING.md).
