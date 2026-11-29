"""Unit tests for idempotent and incremental database loading."""

from pathlib import Path
from src.ingestion.data_generator import generate_all_datasets
from src.ingestion.postgres_loader import get_table_row_counts, load_all_tables


def test_idempotent_and_incremental_load(tmp_path: Path) -> None:
    data_dir = tmp_path / "raw"
    db_path = tmp_path / "test_ecommerce.db"
    db_url = f"sqlite:///{db_path}"

    counts = generate_all_datasets(n_orders=500, output_dir=data_dir, seed=42)

    # First full load
    load_all_tables(data_dir=data_dir, database_url=db_url, incremental=False)
    db_counts_1 = get_table_row_counts(database_url=db_url)
    assert db_counts_1["orders"] == counts["orders"]
    assert db_counts_1["payments"] == counts["payments"]

    # Second full load (idempotency check — no duplicates)
    load_all_tables(data_dir=data_dir, database_url=db_url, incremental=False)
    db_counts_2 = get_table_row_counts(database_url=db_url)
    assert db_counts_2 == db_counts_1

    # Incremental load with no new rows should process 0 rows
    inc_loaded = load_all_tables(data_dir=data_dir, database_url=db_url, incremental=True)
    assert all(v == 0 for v in inc_loaded.values())
