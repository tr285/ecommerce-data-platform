"""Programmatic data lineage definition for the E-Commerce Lakehouse."""

DATA_LINEAGE = {
    "sources": [
        "data/raw/*.csv",
        "postgresql://ecommerce_db",
        "kafka://ecommerce.{customers,products,orders,payments,clickstream}",
    ],
    "bronze": {
        "spark/bronze/customers": ["data/raw/customers.csv", "kafka://ecommerce.customers"],
        "spark/bronze/products": ["data/raw/products.csv", "kafka://ecommerce.products"],
        "spark/bronze/orders": ["data/raw/orders.csv", "kafka://ecommerce.orders"],
        "spark/bronze/order_items": ["data/raw/order_items.csv"],
        "spark/bronze/payments": ["data/raw/payments.csv", "kafka://ecommerce.payments"],
        "spark/bronze/inventory": ["data/raw/inventory.csv"],
        "spark/bronze/reviews": ["data/raw/reviews.csv"],
        "spark/bronze/clickstream": ["data/raw/clickstream.csv", "kafka://ecommerce.clickstream"],
    },
    "silver": {
        "spark/silver/customers": ["spark/bronze/customers"],
        "spark/silver/products": ["spark/bronze/products"],
        "spark/silver/orders": ["spark/bronze/orders", "spark/silver/customers"],
        "spark/silver/order_items": ["spark/bronze/order_items", "spark/silver/orders", "spark/silver/products"],
        "spark/silver/payments": ["spark/bronze/payments", "spark/silver/orders"],
        "spark/silver/inventory": ["spark/bronze/inventory", "spark/silver/products"],
        "spark/silver/reviews": ["spark/bronze/reviews", "spark/silver/customers", "spark/silver/products"],
        "spark/silver/clickstream": ["spark/bronze/clickstream"],
    },
    "gold": {
        "spark/gold/gold_sales_summary": ["spark/silver/orders"],
        "spark/gold/gold_customer_analytics": ["spark/silver/customers", "spark/silver/orders"],
        "spark/gold/gold_product_performance": ["spark/silver/products", "spark/silver/order_items", "spark/silver/reviews"],
        "spark/gold/gold_payment_analytics": ["spark/silver/payments"],
        "spark/gold/gold_inventory_analytics": ["spark/silver/inventory", "spark/silver/products"],
        "spark/gold/gold_daily_revenue": ["spark/silver/orders"],
    },
    "consumers": {
        "ml_churn": ["spark/gold/gold_customer_analytics", "spark/silver/orders"],
        "ml_fraud": ["spark/silver/payments", "spark/silver/orders"],
        "ml_recommendations": ["spark/silver/order_items", "spark/silver/products", "spark/silver/reviews"],
        "ml_forecasting": ["spark/gold/gold_daily_revenue"],
        "fastapi_backend": ["spark/gold/*", "postgresql://ecommerce_db", "databricks://main.ecommerce.*"],
    },
}
