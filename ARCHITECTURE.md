# System Architecture & Design

## End-to-End Architecture

```mermaid
flowchart LR
    A["Data Sources<br/>(CSV / PostgreSQL / Clickstream)"] --> B["Apache Kafka<br/>(ecommerce.* topics + DLQ)"]
    A --> C["PostgreSQL 16<br/>(SQLAlchemy + Alembic)"]
    B --> D["Spark Structured Streaming<br/>(Checkpointing)"]
    C --> E["Bronze Layer<br/>(Raw + Metadata)"]
    D --> E
    E --> F["Silver Layer<br/>(Cleaned, Deduplicated, RI)"]
    F --> G["Gold Layer<br/>(6 Analytical Tables)"]
    F --> H["Data Quality & Governance<br/>(Score + Quarantine)"]
    G --> I["ML Pipelines<br/>(Churn, Fraud, RecSys, Forecast)"]
    I --> J["MLflow Registry & Drift<br/>(Promotion Guard + PSI)"]
    G --> K["FastAPI Backend<br/>(Data + ML + Monitoring APIs)"]
    J --> K
    K --> L["React 19 Dashboard<br/>(12 Interactive Pages)"]
    M["Apache Airflow<br/>(8 Scheduled DAGs)"] --> C
    M --> E
    M --> I
```

## Lakehouse Layers
- **Bronze (`spark/bronze/`)**: Raw immutable records with `ingested_at`, `source_system`, and `source_file` / Kafka metadata.
- **Silver (`spark/silver/`)**: Deduplicated by primary key, normalized timestamps and enums, business-rule filtered (`>= 0`), and referential integrity enforced via `left_semi` joins. Supports Delta Lake `MERGE` when `ENABLE_DELTA_LAKE=true` and Parquet fallback locally.
- **Gold (`spark/gold/`)**:
  1. `gold_sales_summary`
  2. `gold_customer_analytics`
  3. `gold_product_performance`
  4. `gold_payment_analytics`
  5. `gold_inventory_analytics`
  6. `gold_daily_revenue`

## Hardware Optimization (8 GB Apple Silicon)
- Spark local mode configured with `spark.driver.memory=2g`, `spark.sql.shuffle.partitions=4`, and adaptive query execution.
- Docker Compose uses profiles (`streaming`, `mlops`, `orchestration`) so heavy services do not all run simultaneously by default.
