"""Backwards-compatible loader entrypoint using idempotent upsert loader."""

from src.ingestion.postgres_loader import DEFAULT_DATA_DIR, load_all_tables


def main() -> None:
    results = load_all_tables(data_dir=DEFAULT_DATA_DIR, incremental=False)
    print("PostgreSQL loading completed:")
    for table, count in results.items():
        print(f"  {table}: {count:,} rows")


if __name__ == "__main__":
    main()
