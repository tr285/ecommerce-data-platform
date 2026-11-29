"""Reproducible, scalable e-commerce relational dataset generator.

Generates 8 linked datasets:
  customers.csv, products.csv, orders.csv, order_items.csv,
  payments.csv, inventory.csv, reviews.csv, clickstream.csv
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from faker import Faker

DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"

SIZE_PRESETS = {
    "10k": 10_000,
    "100k": 100_000,
    "1m": 1_000_000,
}

CATEGORIES = ["Electronics", "Clothing", "Home", "Books", "Sports"]
CATEGORY_PRICE_RANGES = {
    "Electronics": (45.0, 1800.0),
    "Clothing": (15.0, 250.0),
    "Home": (20.0, 600.0),
    "Books": (8.0, 80.0),
    "Sports": (18.0, 500.0),
}
SEGMENTS = ["VIP", "Regular", "Occasional", "At-Risk"]
SEGMENT_WEIGHTS = [0.15, 0.45, 0.25, 0.15]
PAYMENT_METHODS = ["CREDIT_CARD", "DEBIT_CARD", "UPI", "NET_BANKING", "WALLET"]
PAYMENT_METHOD_WEIGHTS = [0.35, 0.22, 0.20, 0.10, 0.13]
WAREHOUSES = ["US-EAST-1", "US-WEST-2", "EU-CENTRAL-1", "AP-SOUTH-1"]
EVENT_TYPES = [
    "page_view",
    "product_view",
    "add_to_cart",
    "remove_from_cart",
    "checkout_start",
    "purchase",
]
DEVICE_TYPES = ["desktop", "mobile", "tablet"]
REFERRERS = ["direct", "google", "instagram", "email_campaign", "affiliate"]


def _generate_customers(
    n_customers: int,
    rng: np.random.Generator,
    fake: Faker,
    ref_time: datetime,
) -> pd.DataFrame:
    # Pre-generate a pool of names/cities/countries for speed on 100k-1M scales
    pool_size = min(n_customers, 5000)
    first_names = [fake.first_name() for _ in range(pool_size)]
    last_names = [fake.last_name() for _ in range(pool_size)]
    cities = [fake.city() for _ in range(min(n_customers, 1000))]
    countries = [fake.country() for _ in range(min(n_customers, 150))]

    fn_idx = rng.integers(0, len(first_names), size=n_customers)
    ln_idx = rng.integers(0, len(last_names), size=n_customers)
    city_idx = rng.integers(0, len(cities), size=n_customers)
    country_idx = rng.integers(0, len(countries), size=n_customers)
    segments = rng.choice(SEGMENTS, size=n_customers, p=SEGMENT_WEIGHTS)

    days_ago = rng.integers(30, 730, size=n_customers)
    seconds_offset = rng.integers(0, 86400, size=n_customers)
    created_at = [
        ref_time - timedelta(days=int(d), seconds=int(s))
        for d, s in zip(days_ago, seconds_offset)
    ]

    ids = np.arange(1, n_customers + 1)
    fnames = [first_names[i] for i in fn_idx]
    lnames = [last_names[i] for i in ln_idx]
    emails = [
        f"{f.lower()}.{l.lower()}.{cid}@example.com"
        for cid, f, l in zip(ids, fnames, lnames)
    ]

    return pd.DataFrame(
        {
            "customer_id": ids,
            "first_name": fnames,
            "last_name": lnames,
            "email": emails,
            "city": [cities[i] for i in city_idx],
            "country": [countries[i] for i in country_idx],
            "segment": segments,
            "created_at": created_at,
        }
    )


def _generate_products(
    n_products: int,
    rng: np.random.Generator,
    fake: Faker,
    ref_time: datetime,
) -> pd.DataFrame:
    categories = rng.choice(CATEGORIES, size=n_products)
    prices = np.empty(n_products, dtype=float)
    for i, cat in enumerate(categories):
        low, high = CATEGORY_PRICE_RANGES[cat]
        prices[i] = np.round(rng.uniform(low, high), 2)

    cost_prices = np.round(prices * rng.uniform(0.45, 0.75, size=n_products), 2)
    stock_qty = rng.integers(0, 500, size=n_products)
    days_ago = rng.integers(60, 730, size=n_products)
    created_at = [ref_time - timedelta(days=int(d)) for d in days_ago]
    names = [f"{fake.word().title()} {cat} Item {i}" for i, cat in enumerate(categories, 1)]

    return pd.DataFrame(
        {
            "product_id": np.arange(1, n_products + 1),
            "product_name": names,
            "category": categories,
            "price": prices,
            "cost_price": cost_prices,
            "stock_quantity": stock_qty,
            "created_at": created_at,
        }
    )


def _generate_orders_and_items(
    n_orders: int,
    customers_df: pd.DataFrame,
    products_df: pd.DataFrame,
    rng: np.random.Generator,
    ref_time: datetime,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    n_customers = len(customers_df)
    n_products = len(products_df)

    # Weight customer order frequency by segment so churn/LTV signals are realistic
    seg_prob_map = {"VIP": 3.5, "Regular": 1.5, "Occasional": 0.7, "At-Risk": 0.4}
    weights = customers_df["segment"].map(seg_prob_map).to_numpy(dtype=float, copy=True)
    weights /= weights.sum()

    customer_ids = rng.choice(
        customers_df["customer_id"].to_numpy(), size=n_orders, p=weights
    )

    # Seasonal + weekday order date distribution over 365 days
    days_ago = rng.integers(0, 365, size=n_orders)
    # At-Risk customers mostly ordered > 90 days ago
    at_risk_mask = np.isin(
        customer_ids,
        customers_df.loc[customers_df["segment"] == "At-Risk", "customer_id"].to_numpy(),
    )
    days_ago[at_risk_mask] = rng.integers(95, 365, size=int(at_risk_mask.sum()))

    seconds_offset = rng.integers(0, 86400, size=n_orders)
    order_dates = [
        ref_time - timedelta(days=int(d), seconds=int(s))
        for d, s in zip(days_ago, seconds_offset)
    ]

    product_ids = rng.integers(1, n_products + 1, size=n_orders)
    prod_prices = products_df.set_index("product_id")["price"].to_dict()
    unit_prices = np.array([prod_prices[int(pid)] for pid in product_ids], dtype=float)
    quantities = rng.integers(1, 5, size=n_orders)
    discounts = np.round(
        unit_prices * quantities * rng.choice([0.0, 0.0, 0.05, 0.10, 0.15], size=n_orders),
        2,
    )
    total_amounts = np.round(np.maximum(unit_prices * quantities - discounts, 1.0), 2)

    statuses = rng.choice(
        ["COMPLETED", "CANCELLED", "PENDING", "RETURNED"],
        size=n_orders,
        p=[0.74, 0.10, 0.10, 0.06],
    )

    order_ids = np.arange(1, n_orders + 1)

    orders_df = pd.DataFrame(
        {
            "order_id": order_ids,
            "customer_id": customer_ids,
            "order_date": order_dates,
            "total_amount": total_amounts,
            "status": statuses,
        }
    )

    order_items_df = pd.DataFrame(
        {
            "order_item_id": order_ids,
            "order_id": order_ids,
            "product_id": product_ids,
            "quantity": quantities,
            "unit_price": unit_prices,
            "discount_amount": discounts,
        }
    )

    return orders_df, order_items_df


def _generate_payments(
    orders_df: pd.DataFrame,
    rng: np.random.Generator,
) -> pd.DataFrame:
    n_payments = len(orders_df)
    methods = rng.choice(PAYMENT_METHODS, size=n_payments, p=PAYMENT_METHOD_WEIGHTS)
    statuses = rng.choice(
        ["SUCCESS", "FAILED", "PENDING"],
        size=n_payments,
        p=[0.72, 0.18, 0.10],
    )

    delay_minutes = rng.integers(1, 30, size=n_payments)
    payment_timestamps = [
        od + timedelta(minutes=int(m))
        for od, m in zip(orders_df["order_date"], delay_minutes)
    ]

    amounts = orders_df["total_amount"].to_numpy(dtype=float).copy()
    # Inject ~2% anomalous high-value transactions for fraud/anomaly detection
    anomaly_idx = rng.choice(n_payments, size=max(1, int(n_payments * 0.02)), replace=False)
    amounts[anomaly_idx] = np.round(amounts[anomaly_idx] * rng.uniform(4.0, 9.0, size=len(anomaly_idx)), 2)

    return pd.DataFrame(
        {
            "payment_id": np.arange(1, n_payments + 1),
            "order_id": orders_df["order_id"].to_numpy(),
            "payment_method": methods,
            "payment_status": statuses,
            "payment_amount": amounts,
            "payment_timestamp": payment_timestamps,
        }
    )


def _generate_inventory(
    products_df: pd.DataFrame,
    rng: np.random.Generator,
    ref_time: datetime,
) -> pd.DataFrame:
    rows = []
    inv_id = 1
    for _, prod in products_df.iterrows():
        wh = WAREHOUSES[int(prod["product_id"]) % len(WAREHOUSES)]
        days_restock = int(rng.integers(1, 45))
        rows.append(
            {
                "inventory_id": inv_id,
                "product_id": int(prod["product_id"]),
                "warehouse_location": wh,
                "stock_on_hand": int(prod["stock_quantity"]),
                "reorder_level": int(rng.integers(15, 60)),
                "last_restocked_at": ref_time - timedelta(days=days_restock),
                "updated_at": ref_time - timedelta(hours=int(rng.integers(1, 72))),
            }
        )
        inv_id += 1
    return pd.DataFrame(rows)


def _generate_reviews(
    orders_df: pd.DataFrame,
    order_items_df: pd.DataFrame,
    rng: np.random.Generator,
) -> pd.DataFrame:
    completed = orders_df[orders_df["status"] == "COMPLETED"].merge(
        order_items_df[["order_id", "product_id"]], on="order_id", how="inner"
    )
    sample_n = min(len(completed), max(100, int(len(completed) * 0.35)))
    sampled = completed.sample(n=sample_n, random_state=int(rng.integers(0, 100000))).reset_index(drop=True)

    ratings = rng.choice([1, 2, 3, 4, 5], size=sample_n, p=[0.06, 0.07, 0.14, 0.33, 0.40])
    titles = {
        1: "Disappointed with quality",
        2: "Below expectations",
        3: "Average product",
        4: "Good value for money",
        5: "Excellent purchase",
    }
    delay_days = rng.integers(2, 21, size=sample_n)
    review_ts = [
        od + timedelta(days=int(d)) for od, d in zip(sampled["order_date"], delay_days)
    ]

    return pd.DataFrame(
        {
            "review_id": np.arange(1, sample_n + 1),
            "customer_id": sampled["customer_id"].to_numpy(),
            "product_id": sampled["product_id"].to_numpy(),
            "order_id": sampled["order_id"].to_numpy(),
            "rating": ratings,
            "review_title": [titles[int(r)] for r in ratings],
            "review_text": [f"Customer rated this product {int(r)} out of 5 stars." for r in ratings],
            "review_timestamp": review_ts,
        }
    )


def _generate_clickstream(
    n_events: int,
    customers_df: pd.DataFrame,
    products_df: pd.DataFrame,
    rng: np.random.Generator,
    ref_time: datetime,
) -> pd.DataFrame:
    n_sessions = max(100, n_events // 4)
    session_ids = [f"sess_{sid:07d}" for sid in rng.integers(1, n_sessions + 1, size=n_events)]
    customer_ids = rng.choice(customers_df["customer_id"].to_numpy(), size=n_events)
    product_ids = rng.choice(products_df["product_id"].to_numpy(), size=n_events)
    event_types = rng.choice(
        EVENT_TYPES, size=n_events, p=[0.35, 0.30, 0.15, 0.05, 0.08, 0.07]
    )
    devices = rng.choice(DEVICE_TYPES, size=n_events, p=[0.42, 0.48, 0.10])
    referrers = rng.choice(REFERRERS, size=n_events)
    minutes_ago = rng.integers(0, 60 * 24 * 60, size=n_events)
    timestamps = [ref_time - timedelta(minutes=int(m)) for m in minutes_ago]

    return pd.DataFrame(
        {
            "event_id": np.arange(1, n_events + 1),
            "session_id": session_ids,
            "customer_id": customer_ids,
            "product_id": product_ids,
            "event_type": event_types,
            "device_type": devices,
            "referrer": referrers,
            "event_timestamp": timestamps,
        }
    )


def _inject_quality_issues(
    datasets: dict[str, pd.DataFrame],
    error_rate: float,
    rng: np.random.Generator,
) -> dict[str, pd.DataFrame]:
    """Inject controlled missing values and duplicate rows for DQ testing."""
    if error_rate <= 0:
        return datasets

    payments = datasets["payments"].copy()
    n_err = max(1, int(len(payments) * error_rate))
    null_idx = rng.choice(len(payments), size=n_err, replace=False)
    payments.loc[null_idx[: max(1, n_err // 2)], "payment_method"] = None
    payments.loc[null_idx[max(1, n_err // 2) :], "payment_amount"] = -10.0
    dup_rows = payments.iloc[: min(5, len(payments))]
    datasets["payments"] = pd.concat([payments, dup_rows], ignore_index=True)
    return datasets


def generate_all_datasets(
    n_orders: int = 10_000,
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    seed: int = 42,
    error_rate: float = 0.0,
    reference_time: datetime | None = None,
) -> dict[str, int]:
    """Generate all 8 relational e-commerce CSV files and return row counts."""
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    rng = np.random.default_rng(seed)
    fake = Faker()
    Faker.seed(seed)

    ref_time = reference_time or datetime(2026, 11, 1, 12, 0, 0)
    n_customers = max(500, min(50_000, n_orders // 10))
    n_products = max(100, min(5_000, n_orders // 50))
    n_clickstream = min(n_orders * 2, 250_000)

    customers_df = _generate_customers(n_customers, rng, fake, ref_time)
    products_df = _generate_products(n_products, rng, fake, ref_time)
    orders_df, order_items_df = _generate_orders_and_items(
        n_orders, customers_df, products_df, rng, ref_time
    )
    payments_df = _generate_payments(orders_df, rng)
    inventory_df = _generate_inventory(products_df, rng, ref_time)
    reviews_df = _generate_reviews(orders_df, order_items_df, rng)
    clickstream_df = _generate_clickstream(
        n_clickstream, customers_df, products_df, rng, ref_time
    )

    datasets = {
        "customers": customers_df,
        "products": products_df,
        "orders": orders_df,
        "order_items": order_items_df,
        "payments": payments_df,
        "inventory": inventory_df,
        "reviews": reviews_df,
        "clickstream": clickstream_df,
    }

    if error_rate > 0:
        datasets = _inject_quality_issues(datasets, error_rate, rng)

    counts: dict[str, int] = {}
    for name, df in datasets.items():
        df.to_csv(out_path / f"{name}.csv", index=False)
        counts[name] = len(df)

    return counts


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate e-commerce relational datasets.")
    parser.add_argument(
        "--size",
        choices=list(SIZE_PRESETS.keys()),
        default="10k",
        help="Preset dataset size based on order count (default: 10k).",
    )
    parser.add_argument(
        "--orders",
        type=int,
        default=None,
        help="Explicit number of orders to generate (overrides --size).",
    )
    parser.add_argument("--seed", type=int, default=42, help="Random seed.")
    parser.add_argument(
        "--output-dir",
        type=str,
        default=str(DEFAULT_OUTPUT_DIR),
        help="Directory to write generated CSV files.",
    )
    parser.add_argument(
        "--error-rate",
        type=float,
        default=0.0,
        help="Controlled data-quality error injection rate (e.g. 0.01).",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    n_orders = args.orders if args.orders is not None else SIZE_PRESETS[args.size]
    summary = generate_all_datasets(
        n_orders=n_orders,
        output_dir=args.output_dir,
        seed=args.seed,
        error_rate=args.error_rate,
    )
    print("Dataset generation completed:")
    for table, rows in summary.items():
        print(f"  - {table}.csv: {rows:,} rows")
