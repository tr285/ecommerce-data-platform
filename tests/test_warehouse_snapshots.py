"""Verification tests for Databricks warehouse auto-stop and persistent snapshots (Tests 1-6)."""

from pathlib import Path
from fastapi.testclient import TestClient

from backend.config import settings
from backend.databricks_client import get_databricks_client, get_snapshot_store, reset_snapshot_store
from backend.main import app


def test_warehouse_autostop_and_persistence_all_6_scenarios(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "snapshots.db"
    db_url = f"sqlite:///{db_file}"

    monkeypatch.setattr(settings, "snapshot_db_url", db_url)
    monkeypatch.setattr(settings, "use_databricks", True)
    monkeypatch.setattr(settings, "databricks_hostname", "mock.cloud.databricks.com")
    monkeypatch.setattr(settings, "databricks_http_path", "/sql/1.0/warehouses/wh123")
    monkeypatch.setattr(settings, "databricks_token", "mock-token")
    reset_snapshot_store()

    client_obj = get_databricks_client()
    state = {"status": "RUNNING", "revenue": 100000.0, "fail_query": False}

    def fake_status() -> str:
        return state["status"]

    def fake_query(query: str):
        if state["fail_query"]:
            raise RuntimeError("Simulated Databricks query failure / timeout")
        if "gold_payment_analytics" in query and "SUM(total_payments)" in query:
            return [
                {
                    "total_payments": 500,
                    "total_payment_amount": state["revenue"],
                    "successful_payments": 450,
                    "failed_payments": 30,
                    "pending_payments": 20,
                    "successful_payment_amount": state["revenue"] * 0.9,
                    "failed_payment_amount": state["revenue"] * 0.06,
                    "success_rate_percentage": 90.0,
                }
            ]
        if "ORDER BY total_payment_amount DESC" in query:
            return [
                {
                    "payment_method": "CREDIT_CARD",
                    "total_payments": 500,
                    "total_payment_amount": state["revenue"],
                    "successful_payments": 450,
                    "success_rate_percentage": 90.0,
                }
            ]
        return [
            {
                "payment_date": "2026-11-01",
                "total_payments": 500,
                "total_payment_amount": state["revenue"],
                "successful_payments": 450,
                "success_rate_percentage": 90.0,
            }
        ]

    monkeypatch.setattr(client_obj, "get_warehouse_status", fake_status)
    monkeypatch.setattr(client_obj, "execute_query", fake_query)
    monkeypatch.setattr(client_obj, "get_table_versions", lambda: {"gold_payment_analytics": 12})

    # ---------------------------------------------------------
    # TEST 1: Warehouse RUNNING -> generate data -> save snapshot
    # ---------------------------------------------------------
    api_client = TestClient(app)
    res_sum = api_client.get("/api/summary")
    assert res_sum.status_code == 200
    assert res_sum.json()[0]["total_payment_amount"] == 100000.0
    assert api_client.get("/api/payment-methods").status_code == 200
    assert api_client.get("/api/daily-payments").status_code == 200

    wh1 = api_client.get("/api/warehouse/status").json()
    assert wh1["warehouse_status"] == "RUNNING"
    assert wh1["is_stale"] is False
    assert wh1["snapshot_status"] == "LIVE"
    assert wh1["source_table_versions"] == {"gold_payment_analytics": 12}

    # Persist an ML prediction too
    get_snapshot_store().save_ml_prediction(
        "churn", {"customer_id": 1}, {"churn_probability": 0.81, "risk_classification": "HIGH"}
    )

    # ---------------------------------------------------------
    # TEST 2: Stop warehouse -> reload app -> verify old data preserved
    # ---------------------------------------------------------
    state["status"] = "STOPPED"
    reset_snapshot_store()
    reloaded_client = TestClient(app)

    stopped_sum = reloaded_client.get("/api/summary")
    assert stopped_sum.status_code == 200
    assert stopped_sum.json()[0]["total_payment_amount"] == 100000.0

    wh2 = reloaded_client.get("/api/warehouse/status").json()
    assert wh2["warehouse_status"] == "STOPPED"
    assert wh2["is_stale"] is True
    assert wh2["snapshot_status"] == "CACHED_SNAPSHOT"

    # ---------------------------------------------------------
    # TEST 3: Restart warehouse -> refresh -> verify updated results
    # ---------------------------------------------------------
    state["status"] = "RUNNING"
    state["revenue"] = 125000.0
    ref_res = reloaded_client.post("/api/dashboard/refresh")
    assert ref_res.status_code == 200

    updated_sum = reloaded_client.get("/api/summary").json()
    assert updated_sum[0]["total_payment_amount"] == 125000.0
    wh3 = reloaded_client.get("/api/warehouse/status").json()
    assert wh3["warehouse_status"] == "RUNNING"
    assert wh3["is_stale"] is False

    # ---------------------------------------------------------
    # TEST 4: Simulate query failure -> verify previous snapshot preserved
    # ---------------------------------------------------------
    state["fail_query"] = True
    fail_refresh = reloaded_client.post("/api/dashboard/refresh")
    assert fail_refresh.status_code == 200

    preserved_sum = reloaded_client.get("/api/summary").json()
    assert preserved_sum[0]["total_payment_amount"] == 125000.0
    wh4 = reloaded_client.get("/api/warehouse/status").json()
    assert wh4["warehouse_status"] == "QUERY_FAILED"
    assert wh4["is_stale"] is True
    assert wh4["last_error"] is not None

    # ---------------------------------------------------------
    # TEST 5: Restart FastAPI -> verify snapshots & ML history still exist
    # ---------------------------------------------------------
    state["status"] = "STOPPED"
    state["fail_query"] = False
    reset_snapshot_store()
    restarted_api = TestClient(app)
    assert restarted_api.get("/api/summary").json()[0]["total_payment_amount"] == 125000.0
    ml_hist = restarted_api.get("/api/ml/history?prediction_type=churn").json()
    assert len(ml_hist) == 1
    assert ml_hist[0]["output"]["risk_classification"] == "HIGH"

    # ---------------------------------------------------------
    # TEST 6: Restart database -> verify persisted snapshots remain
    # ---------------------------------------------------------
    get_snapshot_store().dispose()
    reset_snapshot_store()
    reconnected_store = get_snapshot_store()
    latest = reconnected_store.get_latest_snapshot("summary")
    assert latest is not None
    assert latest["payload"][0]["total_payment_amount"] == 125000.0
