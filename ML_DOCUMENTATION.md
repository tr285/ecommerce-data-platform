# Machine Learning & MLOps Documentation

## 1. Customer Churn Prediction (`src/ml/churn_pipeline.py`)
- **Target Definition (Leak-Free)**: Timeline is split at `cutoff_date = max_order_date - 90 days`. Features are computed strictly from orders `<= cutoff_date`; `is_churned = 1` if the customer placed zero orders in `(cutoff_date, max_order_date]`.
- **Algorithms**: Logistic Regression, Random Forest, XGBoost (with `StratifiedKFold` + `GridSearchCV`).
- **Metrics**: Accuracy, Precision, Recall, F1-Score, ROC-AUC, Confusion Matrix, Feature Importance.

## 2. Payment Fraud & Anomaly Detection (`src/ml/fraud_pipeline.py`)
- **Mode**: Unsupervised anomaly detection (distinct from confirmed fraud classification, as ground-truth fraud labels are not present in raw payment events).
- **Algorithms**: Isolation Forest + Local Outlier Factor (LOF) consensus analysis.
- **Features**: `payment_amount`, `amount_to_customer_avg_ratio`, `tx_count_customer`, `time_since_prev_tx_min`, `is_failed_or_pending`, `method_code`.

## 3. Product Recommendation (`src/ml/recommendation_pipeline.py`)
- **Approach**: Hybrid Collaborative Filtering (`TruncatedSVD` on user-item interaction matrix) + Content-Based similarity (category + normalized price) + popularity fallback for cold-start users.
- **Evaluation**: `Precision@K`, `Recall@K`, `NDCG@K` on a chronological 80/20 split.

## 4. Sales & Demand Forecasting (`src/ml/forecasting_pipeline.py`)
- **Split**: Strict chronological 80/20 split (no future leakage).
- **Algorithms**: 7-day Moving Average baseline, ARIMA(2,1,2), and Random Forest Regressor with calendar + lag features (`lag_1`, `lag_7`, `rolling_mean_7`, `dayofweek`, `month`, `is_weekend`).
- **Metrics**: MAE, RMSE, MAPE.

## 5. MLOps (`src/mlops/registry.py`, `src/mlops/drift.py`)
- MLflow experiment tracking + local `models/registry.json` with automatic promotion guard (never promotes an inferior model) and version rollback.
- Population Stability Index (PSI) drift monitoring on `orders.total_amount` and `payments.payment_amount`.
