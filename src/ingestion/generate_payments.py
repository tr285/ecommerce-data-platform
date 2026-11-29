"""Backwards-compatible payment generator using unified order schema."""

from pathlib import Path
import numpy as np
import pandas as pd

from src.ingestion.data_generator import DEFAULT_OUTPUT_DIR, _generate_payments


def main() -> None:
    orders_path = DEFAULT_OUTPUT_DIR / "orders.csv"
    orders_df = pd.read_csv(orders_path)
    orders_df["order_date"] = pd.to_datetime(orders_df["order_date"])
    rng = np.random.default_rng(42)
    payments_df = _generate_payments(orders_df, rng)
    payments_df.to_csv(DEFAULT_OUTPUT_DIR / "payments.csv", index=False)
    print(f"Payment data generated: {len(payments_df):,} rows")


if __name__ == "__main__":
    main()
