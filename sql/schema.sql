-- PostgreSQL Relational Schema for E-Commerce Data Platform

CREATE TABLE IF NOT EXISTS customers (
    customer_id INTEGER PRIMARY KEY,
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    city VARCHAR(120),
    country VARCHAR(120),
    segment VARCHAR(50) NOT NULL DEFAULT 'Regular',
    created_at TIMESTAMP NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_customers_email ON customers (email);
CREATE INDEX IF NOT EXISTS ix_customers_segment ON customers (segment);
CREATE INDEX IF NOT EXISTS ix_customers_created_at ON customers (created_at);

CREATE TABLE IF NOT EXISTS products (
    product_id INTEGER PRIMARY KEY,
    product_name VARCHAR(255) NOT NULL,
    category VARCHAR(100) NOT NULL,
    price DOUBLE PRECISION NOT NULL CHECK (price >= 0),
    cost_price DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    stock_quantity INTEGER NOT NULL DEFAULT 0 CHECK (stock_quantity >= 0),
    created_at TIMESTAMP NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_products_category ON products (category);

CREATE TABLE IF NOT EXISTS orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    order_date TIMESTAMP NOT NULL,
    total_amount DOUBLE PRECISION NOT NULL CHECK (total_amount >= 0),
    status VARCHAR(30) NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_orders_customer_id ON orders (customer_id);
CREATE INDEX IF NOT EXISTS ix_orders_order_date ON orders (order_date);
CREATE INDEX IF NOT EXISTS ix_orders_status ON orders (status);

CREATE TABLE IF NOT EXISTS order_items (
    order_item_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders(order_id),
    product_id INTEGER NOT NULL REFERENCES products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price DOUBLE PRECISION NOT NULL CHECK (unit_price >= 0),
    discount_amount DOUBLE PRECISION NOT NULL DEFAULT 0.0
);

CREATE INDEX IF NOT EXISTS ix_order_items_order_id ON order_items (order_id);
CREATE INDEX IF NOT EXISTS ix_order_items_product_id ON order_items (product_id);

CREATE TABLE IF NOT EXISTS payments (
    payment_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders(order_id),
    payment_method VARCHAR(50) NOT NULL,
    payment_status VARCHAR(30) NOT NULL,
    payment_amount DOUBLE PRECISION NOT NULL CHECK (payment_amount >= 0),
    payment_timestamp TIMESTAMP NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_payments_order_id ON payments (order_id);
CREATE INDEX IF NOT EXISTS ix_payments_method ON payments (payment_method);
CREATE INDEX IF NOT EXISTS ix_payments_status ON payments (payment_status);
CREATE INDEX IF NOT EXISTS ix_payments_timestamp ON payments (payment_timestamp);

CREATE TABLE IF NOT EXISTS inventory (
    inventory_id INTEGER PRIMARY KEY,
    product_id INTEGER NOT NULL REFERENCES products(product_id),
    warehouse_location VARCHAR(100) NOT NULL,
    stock_on_hand INTEGER NOT NULL CHECK (stock_on_hand >= 0),
    reorder_level INTEGER NOT NULL,
    last_restocked_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_inventory_product_id ON inventory (product_id);
CREATE INDEX IF NOT EXISTS ix_inventory_warehouse ON inventory (warehouse_location);

CREATE TABLE IF NOT EXISTS reviews (
    review_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    product_id INTEGER NOT NULL REFERENCES products(product_id),
    order_id INTEGER NOT NULL REFERENCES orders(order_id),
    rating INTEGER NOT NULL CHECK (rating >= 1 AND rating <= 5),
    review_title VARCHAR(255),
    review_text TEXT,
    review_timestamp TIMESTAMP NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_reviews_product_id ON reviews (product_id);
CREATE INDEX IF NOT EXISTS ix_reviews_customer_id ON reviews (customer_id);

CREATE TABLE IF NOT EXISTS clickstream (
    event_id INTEGER PRIMARY KEY,
    session_id VARCHAR(64) NOT NULL,
    customer_id INTEGER REFERENCES customers(customer_id),
    product_id INTEGER REFERENCES products(product_id),
    event_type VARCHAR(50) NOT NULL,
    device_type VARCHAR(50) NOT NULL,
    referrer VARCHAR(100),
    event_timestamp TIMESTAMP NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_clickstream_session_id ON clickstream (session_id);
CREATE INDEX IF NOT EXISTS ix_clickstream_customer_id ON clickstream (customer_id);
CREATE INDEX IF NOT EXISTS ix_clickstream_event_timestamp ON clickstream (event_timestamp);
CREATE INDEX IF NOT EXISTS ix_clickstream_event_type ON clickstream (event_type);

CREATE TABLE IF NOT EXISTS pipeline_watermarks (
    table_name VARCHAR(100) PRIMARY KEY,
    last_loaded_id INTEGER NOT NULL DEFAULT 0,
    last_loaded_timestamp TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
