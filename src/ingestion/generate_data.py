"""Backwards-compatible entrypoint for dataset generation."""

from src.ingestion.data_generator import DEFAULT_OUTPUT_DIR, generate_all_datasets


def main() -> None:
    counts = generate_all_datasets(n_orders=10_000, output_dir=DEFAULT_OUTPUT_DIR, seed=42)
    print("Data generation completed.")
    for name, count in counts.items():
        print(f"  {name}: {count:,}")


if __name__ == "__main__":
    main()
