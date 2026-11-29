-- Persistent Unity Catalog & Delta Lake Medallion Schema
-- Preserves existing catalog `dataengineering`, schemas, and tables.

CREATE CATALOG IF NOT EXISTS dataengineering;
USE CATALOG dataengineering;

CREATE SCHEMA IF NOT EXISTS bronze;
CREATE SCHEMA IF NOT EXISTS silver;
CREATE SCHEMA IF NOT EXISTS gold;

-- =========================================================
-- GOLD ANALYTICAL DELTA TABLES
-- =========================================================

CREATE TABLE IF NOT EXISTS dataengineering.gold.gold_sales_summary (
    status STRING,
    total_orders BIGINT,
    unique_customers BIGINT,
    total_revenue DOUBLE,
    avg_order_value DOUBLE,
    updated_at TIMESTAMP
) USING DELTA;

CREATE TABLE IF NOT EXISTS dataengineering.gold.gold_customer_analytics (
    customer_id BIGINT,
    first_name STRING,
    last_name STRING,
    email STRING,
    segment STRING,
    total_orders BIGINT,
    total_spending DOUBLE,
    avg_order_value DOUBLE,
    days_since_last_purchase INT,
    customer_lifetime_days INT,
    returned_orders BIGINT,
    updated_at TIMESTAMP
) USING DELTA;

CREATE TABLE IF NOT EXISTS dataengineering.gold.gold_product_performance (
    product_id BIGINT,
    product_name STRING,
    category STRING,
    price DOUBLE,
    units_sold BIGINT,
    net_revenue DOUBLE,
    order_count BIGINT,
    avg_rating DOUBLE,
    review_count BIGINT,
    updated_at TIMESTAMP
) USING DELTA;

CREATE TABLE IF NOT EXISTS dataengineering.gold.gold_payment_analytics (
    payment_method STRING,
    total_payments BIGINT,
    total_payment_amount DOUBLE,
    successful_payments BIGINT,
    failed_payments BIGINT,
    pending_payments BIGINT,
    success_rate_percentage DOUBLE,
    updated_at TIMESTAMP
) USING DELTA;

CREATE TABLE IF NOT EXISTS dataengineering.gold.gold_inventory_analytics (
    inventory_id BIGINT,
    product_id BIGINT,
    product_name STRING,
    category STRING,
    warehouse_location STRING,
    stock_on_hand INT,
    reorder_level INT,
    needs_reorder BOOLEAN,
    stock_value DOUBLE,
    updated_at TIMESTAMP
) USING DELTA;

CREATE TABLE IF NOT EXISTS dataengineering.gold.gold_daily_revenue (
    order_date_day DATE,
    total_orders BIGINT,
    completed_orders BIGINT,
    total_revenue DOUBLE,
    avg_order_value DOUBLE,
    unique_customers BIGINT,
    updated_at TIMESTAMP
) USING DELTA
PARTITIONED BY (order_date_day);
