"""Unit tests for Data Quality validation and quarantine."""

from pathlib import Path
import pandas as pd

from src.ingestion.data_generator import generate_all_datasets
from src.quality.validator import run_data_quality_checks


def test_data_quality_clean_and_dirty(tmp_path: Path) -> None:
    clean_dir = tmp_path / "clean"
    generate_all_datasets(n_orders=200, output_dir=clean_dir, seed=42, error_rate=0.0)
    clean_report = run_data_quality_checks(
        data_dir=clean_dir,
        quarantine_dir=tmp_path / "q_clean",
        report_path=tmp_path / "dq_clean.json",
    )
    assert clean_report.quality_score == 100.0

    dirty_dir = tmp_path / "dirty"
    generate_all_datasets(n_orders=200, output_dir=dirty_dir, seed=42, error_rate=0.05)
    dirty_report = run_data_quality_checks(
        data_dir=dirty_dir,
        quarantine_dir=tmp_path / "q_dirty",
        report_path=tmp_path / "dq_dirty.json",
    )
    assert dirty_report.quality_score < 100.0
    assert (tmp_path / "q_dirty" / "payments_rejected.csv").exists()
