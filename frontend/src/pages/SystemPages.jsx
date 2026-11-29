import { api } from "../api";

export function SettingsPage({ theme, onToggleTheme, warehouseStatus, onWakeSync }) {
  return (
    <div className="page-stack">
      <div className="panel">
        <h3>Appearance & Workspace Preferences</h3>
        <div className="panel-header-row" style={{ marginBottom: 0 }}>
          <div>
            <strong>Color Theme</strong>
            <p className="topbar-sub">Current theme: {theme === "dark" ? "Dark Mode" : "Light Mode"}</p>
          </div>
          <button className="btn-primary" onClick={onToggleTheme}>
            Switch to {theme === "dark" ? "Light Mode" : "Dark Mode"}
          </button>
        </div>
      </div>

      <div className="panel">
        <h3>Backend & Warehouse Connection</h3>
        <div className="table-wrap">
          <table>
            <tbody>
              <tr>
                <th>API Base URL</th>
                <td>{api.baseUrl}</td>
              </tr>
              <tr>
                <th>Warehouse Status</th>
                <td><span className="badge">{warehouseStatus?.warehouse_status || "UNKNOWN"}</span></td>
              </tr>
              <tr>
                <th>Snapshot Status</th>
                <td><span className="badge">{warehouseStatus?.snapshot_status || "UNKNOWN"}</span></td>
              </tr>
              <tr>
                <th>Last Successful Refresh</th>
                <td>{warehouseStatus?.last_successful_refresh || "N/A"}</td>
              </tr>
              <tr>
                <th>Data Freshness</th>
                <td>{warehouseStatus?.data_freshness || "unknown"}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div style={{ marginTop: 14 }}>
          <button className="btn-primary" onClick={onWakeSync}>
            Trigger Warehouse Sync & Snapshot Refresh
          </button>
        </div>
      </div>
    </div>
  );
}

export function DocumentationPage() {
  return (
    <div className="page-stack">
      <div className="panel">
        <h3>Platform Architecture</h3>
        <p className="topbar-sub" style={{ fontSize: 14, lineHeight: 1.6 }}>
          This platform ingests 8 relational e-commerce entities via Python generators, PostgreSQL
          (SQLAlchemy + Alembic), and Apache Kafka (`ecommerce.*` topics + DLQ), processes them
          through PySpark Medallion layers (Bronze → Silver → Gold Delta Lake), orchestrates jobs
          with 8 Airflow DAGs, trains 4 ML models tracked in MLflow, and serves live + persisted
          snapshots via FastAPI.
        </p>
      </div>

      <div className="panel">
        <h3>Databricks Auto-Stop & Snapshot Persistence</h3>
        <p className="topbar-sub" style={{ fontSize: 14, lineHeight: 1.6 }}>
          Databricks Free Edition Serverless Starter Warehouses automatically stop after 10 minutes
          of inactivity. Every successful Gold query saves a durable snapshot to PostgreSQL/SQLite.
          When the warehouse is stopped, the dashboard serves the latest valid snapshot with a clear
          stale-data banner and allows manual wake-up via <strong>Sync Warehouse</strong>.
        </p>
      </div>

      <div className="panel">
        <h3>API Endpoints Reference</h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Method</th>
                <th>Endpoint</th>
                <th>Purpose</th>
              </tr>
            </thead>
            <tbody>
              <tr><td>GET</td><td>/api/health</td><td>Backend health & active data source</td></tr>
              <tr><td>GET</td><td>/api/warehouse/status</td><td>Warehouse state, freshness & stale indicator</td></tr>
              <tr><td>POST</td><td>/api/dashboard/refresh</td><td>Wake warehouse & sync Gold snapshots</td></tr>
              <tr><td>GET</td><td>/api/summary, /api/sales, /api/payments</td><td>Gold analytical datasets</td></tr>
              <tr><td>POST</td><td>/api/ml/churn/predict, /fraud/detect, /recommend, /forecast</td><td>Real-time ML inference</td></tr>
              <tr><td>GET</td><td>/api/ml/models, /api/ml/metrics, /api/ml/drift</td><td>MLflow registry & PSI drift monitoring</td></tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
