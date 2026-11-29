"""Data quality validation, scoring, and quarantine handling."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pandas as pd

EXPECTED_SCHEMAS: dict[str, dict[str, Any]] = {
    "customers": {
        "pk": "customer_id",
        "required": ["customer_id", "first_name", "last_name", "email", "created_at"],
        "ts_col": "created_at",
    },
    "products": {
        "pk": "product_id",
        "required": ["product_id", "product_name", "category", "price", "stock_quantity"],
        "ts_col": "created_at",
    },
    "orders": {
        "pk": "order_id",
        "required": ["order_id", "customer_id", "order_date", "total_amount", "status"],
        "ts_col": "order_date",
    },
    "order_items": {
        "pk": "order_item_id",
        "required": ["order_item_id", "order_id", "product_id", "quantity", "unit_price"],
        "ts_col": None,
    },
    "payments": {
        "pk": "payment_id",
        "required": [
            "payment_id",
            "order_id",
            "payment_method",
            "payment_status",
            "payment_amount",
            "payment_timestamp",
        ],
        "ts_col": "payment_timestamp",
    },
    "inventory": {
        "pk": "inventory_id",
        "required": ["inventory_id", "product_id", "warehouse_location", "stock_on_hand"],
        "ts_col": "updated_at",
    },
    "reviews": {
        "pk": "review_id",
        "required": ["review_id", "customer_id", "product_id", "order_id", "rating"],
        "ts_col": "review_timestamp",
    },
    "clickstream": {
        "pk": "event_id",
        "required": ["event_id", "session_id", "event_type", "device_type", "event_timestamp"],
        "ts_col": "event_timestamp",
    },
}


@dataclass
class CheckResult:
    table: str
    rule_name: str
    passed: bool
    details: str
    failed_rows: int = 0


@dataclass
class DataQualityReport:
    generated_at: str
    total_checks: int
    passed_checks: int
    quality_score: float
    checks: list[CheckResult] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "generated_at": self.generated_at,
            "total_checks": self.total_checks,
            "passed_checks": self.passed_checks,
            "quality_score": self.quality_score,
            "checks": [asdict(c) for c in self.checks],
        }


def run_data_quality_checks(
    data_dir: Path | str = "data/raw",
    quarantine_dir: Path | str = "data/quarantine",
    report_path: Path | str = "data/quality/dq_report.json",
    freshness_max_age_days: int = 3650,
) -> DataQualityReport:
    """Execute schema, null, duplicate, RI, business rule, and freshness checks."""
    raw_path = Path(data_dir)
    q_path = Path(quarantine_dir)
    q_path.mkdir(parents=True, exist_ok=True)
    Path(report_path).parent.mkdir(parents=True, exist_ok=True)

    dfs: dict[str, pd.DataFrame] = {}
    checks: list[CheckResult] = []

    for table, cfg in EXPECTED_SCHEMAS.items():
        csv_file = raw_path / f"{table}.csv"
        if not csv_file.exists():
            checks.append(CheckResult(table, "file_exists", False, f"Missing {csv_file.name}"))
            continue

        df = pd.read_csv(csv_file)
        dfs[table] = df

        # 1. Schema validation
        missing_cols = [c for c in cfg["required"] if c not in df.columns]
        checks.append(
            CheckResult(
                table,
                "schema_validation",
                len(missing_cols) == 0,
                "All required columns present" if not missing_cols else f"Missing: {missing_cols}",
            )
        )
        if missing_cols:
            continue

        # 2. Null checks
        null_mask = df[cfg["required"]].isna().any(axis=1)
        null_count = int(null_mask.sum())
        checks.append(
            CheckResult(
                table,
                "null_check",
                null_count == 0,
                f"{null_count} rows with nulls in required columns",
                null_count,
            )
        )

        # 3. Duplicate PK check
        pk = cfg["pk"]
        dup_mask = df.duplicated(subset=[pk], keep="first")
        dup_count = int(dup_mask.sum())
        checks.append(
            CheckResult(
                table,
                "duplicate_pk_check",
                dup_count == 0,
                f"{dup_count} duplicate {pk} rows",
                dup_count,
            )
        )

        # 4. Quarantine invalid rows (nulls or duplicates)
        invalid_mask = null_mask | dup_mask
        if invalid_mask.any():
            df[invalid_mask].to_csv(q_path / f"{table}_rejected.csv", index=False)

        # 5. Freshness check
        ts_col = cfg["ts_col"]
        if ts_col and ts_col in df.columns and not df[ts_col].dropna().empty:
            max_ts = pd.to_datetime(df[ts_col], errors="coerce").max()
            is_fresh = pd.notna(max_ts) and (
                datetime.utcnow() - max_ts.to_pydatetime()
            ) <= timedelta(days=freshness_max_age_days)
            checks.append(
                CheckResult(
                    table,
                    "freshness_check",
                    bool(is_fresh),
                    f"Latest {ts_col}: {max_ts}",
                )
            )

    # 6. Referential integrity checks
    if "orders" in dfs and "customers" in dfs:
        orphans = int((~dfs["orders"]["customer_id"].isin(dfs["customers"]["customer_id"])).sum())
        checks.append(
            CheckResult(
                "orders",
                "ri_customer_id",
                orphans == 0,
                f"{orphans} orders with missing customer_id",
                orphans,
            )
        )
    if "payments" in dfs and "orders" in dfs:
        orphans = int((~dfs["payments"]["order_id"].isin(dfs["orders"]["order_id"])).sum())
        checks.append(
            CheckResult(
                "payments",
                "ri_order_id",
                orphans == 0,
                f"{orphans} payments with missing order_id",
                orphans,
            )
        )

    # 7. Business rules
    if "payments" in dfs:
        neg_amt = int((dfs["payments"]["payment_amount"] < 0).sum())
        if neg_amt > 0:
            neg_df = dfs["payments"][dfs["payments"]["payment_amount"] < 0]
            neg_df.to_csv(q_path / "payments_business_rule_rejected.csv", index=False)
        checks.append(
            CheckResult(
                "payments",
                "business_rule_non_negative_amount",
                neg_amt == 0,
                f"{neg_amt} payments with negative amount",
                neg_amt,
            )
        )
    if "reviews" in dfs:
        bad_rating = int((~dfs["reviews"]["rating"].between(1, 5)).sum())
        checks.append(
            CheckResult(
                "reviews",
                "business_rule_rating_range",
                bad_rating == 0,
                f"{bad_rating} reviews outside rating [1, 5]",
                bad_rating,
            )
        )

    total = len(checks)
    passed = sum(1 for c in checks if c.passed)
    score = round((passed / total) * 100.0, 2) if total > 0 else 0.0

    report = DataQualityReport(
        generated_at=datetime.utcnow().isoformat(),
        total_checks=total,
        passed_checks=passed,
        quality_score=score,
        checks=checks,
    )
    Path(report_path).write_text(json.dumps(report.to_dict(), indent=2))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Data Quality validation suite.")
    parser.add_argument("--data-dir", default="data/raw")
    parser.add_argument("--report-path", default="data/quality/dq_report.json")
    args = parser.parse_args()

    rep = run_data_quality_checks(data_dir=args.data_dir, report_path=args.report_path)
    print(f"Data Quality Score: {rep.quality_score}% ({rep.passed_checks}/{rep.total_checks} checks passed)")
