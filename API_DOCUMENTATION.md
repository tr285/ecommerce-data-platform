# API Documentation

Base URL: `http://127.0.0.1:8000` (Swagger UI at `/docs`)

## Health & Data Endpoints
- `GET /api/health` — Service health and active data source (`local` or `databricks`).
- `GET /api/summary` — Overall payment KPIs.
- `GET /api/payment-methods` — Payment volume and success rate by method.
- `GET /api/daily-payments` — Daily payment totals and success rates.
- `GET /api/sales?start_date=&end_date=` — Sales KPIs, daily revenue, category and status breakdowns.
- `GET /api/customers?page=1&page_size=20&search=&segment=` — Paginated customer analytics.
- `GET /api/products?page=1&page_size=20&search=&category=` — Paginated product performance.
- `GET /api/orders?page=1&page_size=20&status=` — Paginated orders.
- `GET /api/payments?page=1&page_size=20&method=&status=` — Paginated payments.
- `GET /api/events/recent?limit=25` — Recent clickstream events.
- `GET /api/pipeline/status` — Raw table counts, Gold tables, and Data Quality report.

## ML Inference Endpoints
- `POST /api/ml/churn/predict` — Returns `churn_probability` and `risk_classification`.
- `POST /api/ml/fraud/detect` — Returns `anomaly_score`, `risk_classification`, and `is_anomalous`.
- `POST /api/ml/recommend` — Returns Top-N personalized product recommendations.
- `POST /api/ml/forecast` — Returns daily and 7-day revenue forecasts.

## MLOps Endpoints
- `GET /api/ml/models` — Registered model versions and stages (`Production` / `Staging` / `Archived`).
- `GET /api/ml/metrics` — Latest evaluation metrics for all 4 ML models.
- `GET /api/ml/drift` — Feature drift PSI report.
- `POST /api/ml/models/{model_name}/rollback` — Protected by `X-API-Key` when `API_AUTH_KEY` is set.
