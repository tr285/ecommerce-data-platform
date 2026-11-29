# Deployment & Operations Guide

## Local Development (8 GB Apple Silicon Friendly)

1. **Create virtual environment & install dependencies**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt -r backend/requirements.txt
   ```
2. **Generate 10k dataset, run Data Quality, and train ML models**
   ```bash
   python -m src.ingestion.data_generator --size 10k --seed 42
   python -m src.quality.validator
   python -m src.ml.churn_pipeline
   python -m src.ml.fraud_pipeline
   python -m src.ml.recommendation_pipeline
   python -m src.ml.forecasting_pipeline
   ```
3. **Start Backend & Frontend**
   ```bash
   uvicorn backend.main:app --reload --port 8000
   cd frontend && npm install && npm run dev
   ```

## Docker Compose (Profile-Based)

- **Core stack (PostgreSQL + FastAPI + React)**:
  ```bash
  docker compose up -d --build
  ```
- **Enable Kafka streaming**:
  ```bash
  docker compose --profile streaming up -d
  ```
- **Enable MLflow**:
  ```bash
  docker compose --profile mlops up -d
  ```
- **Enable Airflow**:
  ```bash
  docker compose --profile orchestration up -d
  ```

## Kafka Pipeline Commands
```bash
# Publish payments to ecommerce.payments
python -m src.streaming.kafka_producer --entity payments --limit 100
# Consume with idempotency & DLQ
python -m src.streaming.kafka_consumer --topic ecommerce.payments
# Spark Structured Streaming
python -m src.streaming.kafka_bronze_stream --topic ecommerce.payments --trigger-once
```
