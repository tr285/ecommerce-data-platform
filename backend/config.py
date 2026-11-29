"""Environment-based configuration for the FastAPI backend."""

from __future__ import annotations

import os
import re
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent

load_dotenv(BASE_DIR / ".env")
load_dotenv(PROJECT_ROOT / ".env")


class Settings:
    """Application settings loaded strictly from environment variables."""

    def __init__(self) -> None:
        self.app_title = "E-Commerce Data & AI Platform API"
        self.app_version = "2.1.0"
        self.databricks_hostname = os.getenv("DATABRICKS_SERVER_HOSTNAME")
        self.databricks_http_path = os.getenv("DATABRICKS_HTTP_PATH")
        self.databricks_token = os.getenv("DATABRICKS_TOKEN")
        self.databricks_catalog = os.getenv("DATABRICKS_CATALOG", "dataengineering")
        self.databricks_schema = os.getenv("DATABRICKS_SCHEMA", "gold")
        self.databricks_query_timeout_sec = int(
            os.getenv("DATABRICKS_QUERY_TIMEOUT_SEC", "45")
        )
        self.use_databricks = (
            os.getenv("USE_DATABRICKS", "false").lower() == "true"
            and all(
                [
                    self.databricks_hostname,
                    self.databricks_http_path,
                    self.databricks_token,
                ]
            )
        )
        self.snapshot_db_url = os.getenv(
            "SNAPSHOT_DATABASE_URL",
            f"sqlite:///{PROJECT_ROOT / 'data' / 'snapshots' / 'ecommerce_snapshots.db'}",
        )
        self.data_dir = Path(os.getenv("DATA_DIR", str(PROJECT_ROOT / "data" / "raw")))
        self.gold_dir = Path(os.getenv("GOLD_DIR", str(PROJECT_ROOT / "spark" / "gold")))
        self.models_dir = Path(os.getenv("MODELS_DIR", str(PROJECT_ROOT / "models")))
        self.dq_report_path = Path(
            os.getenv("DQ_REPORT_PATH", str(PROJECT_ROOT / "data" / "quality" / "dq_report.json"))
        )
        self.api_auth_key = os.getenv("API_AUTH_KEY", "")
        self.cors_origins = [
            "http://localhost:5173",
            "http://localhost:5174",
            "http://127.0.0.1:5173",
            "http://127.0.0.1:5174",
            "https://ecommerce-data-platform-alpha.vercel.app",
        ]

    @property
    def warehouse_id(self) -> str | None:
        if not self.databricks_http_path:
            return None
        match = re.search(r"/warehouses/([a-zA-Z0-9_-]+)", self.databricks_http_path)
        return match.group(1) if match else None


settings = Settings()
