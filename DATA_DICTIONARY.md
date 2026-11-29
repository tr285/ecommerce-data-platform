# Data Dictionary

## Source & Silver Entities

| Table | Primary Key | Key Columns | Foreign Keys |
|---|---|---|---|
| `customers` | `customer_id` | `first_name`, `last_name`, `email`, `city`, `country`, `segment`, `created_at` | — |
| `products` | `product_id` | `product_name`, `category`, `price`, `cost_price`, `stock_quantity`, `created_at` | — |
| `orders` | `order_id` | `customer_id`, `order_date`, `total_amount`, `status` | `customer_id -> customers` |
| `order_items` | `order_item_id` | `order_id`, `product_id`, `quantity`, `unit_price`, `discount_amount` | `order_id -> orders`, `product_id -> products` |
| `payments` | `payment_id` | `order_id`, `payment_method`, `payment_status`, `payment_amount`, `payment_timestamp` | `order_id -> orders` |
| `inventory` | `inventory_id` | `product_id`, `warehouse_location`, `stock_on_hand`, `reorder_level`, `last_restocked_at`, `updated_at` | `product_id -> products` |
| `reviews` | `review_id` | `customer_id`, `product_id`, `order_id`, `rating`, `review_title`, `review_text`, `review_timestamp` | `customer_id`, `product_id`, `order_id` |
| `clickstream` | `event_id` | `session_id`, `customer_id`, `product_id`, `event_type`, `device_type`, `referrer`, `event_timestamp` | `customer_id`, `product_id` |

## Gold Analytical Tables

1. `gold_sales_summary`: `status`, `total_orders`, `unique_customers`, `total_revenue`, `avg_order_value`
2. `gold_customer_analytics`: `customer_id`, `segment`, `total_orders`, `total_spending`, `avg_order_value`, `days_since_last_purchase`, `customer_lifetime_days`, `returned_orders`
3. `gold_product_performance`: `product_id`, `product_name`, `category`, `price`, `units_sold`, `net_revenue`, `order_count`, `avg_rating`, `review_count`
4. `gold_payment_analytics`: `payment_method`, `total_payments`, `total_payment_amount`, `successful_payments`, `failed_payments`, `pending_payments`, `success_rate_percentage`
5. `gold_inventory_analytics`: `inventory_id`, `product_id`, `warehouse_location`, `stock_on_hand`, `reorder_level`, `needs_reorder`, `stock_value`
6. `gold_daily_revenue`: `order_date_day`, `total_orders`, `completed_orders`, `total_revenue`, `avg_order_value`, `unique_customers`
