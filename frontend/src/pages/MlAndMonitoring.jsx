import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Cpu,
  Database,
  Layers,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../api";
import { KpiCard } from "../components/UiPrimitives";
import { formatCompactCurrency, formatCurrency, formatNumber } from "../utils/formatters";

export function RealTimeEventsPage() {
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(true);

  const loadEvents = () => {
    setLoading(true);
    api
      .recentEvents(25)
      .then((res) => setEvents(res))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    let active = true;
    api
      .recentEvents(25)
      .then((res) => active && setEvents(res))
      .finally(() => active && setLoading(false));
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="page-stack">
      <div className="panel">
        <div className="panel-header-row">
          <h3>Recent Clickstream & Stream Events</h3>
          <button className="btn-secondary" onClick={loadEvents} disabled={loading}>
            <RefreshCw size={14} /> {loading ? "Refreshing..." : "Refresh Events"}
          </button>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Event ID</th>
                <th>Session</th>
                <th>Customer</th>
                <th>Product</th>
                <th>Type</th>
                <th>Device</th>
                <th>Referrer</th>
                <th>Timestamp</th>
              </tr>
            </thead>
            <tbody>
              {events.map((e) => (
                <tr key={e.event_id}>
                  <td>{e.event_id}</td>
                  <td>{e.session_id}</td>
                  <td>{e.customer_id}</td>
                  <td>{e.product_id}</td>
                  <td><span className="badge">{e.event_type}</span></td>
                  <td>{e.device_type}</td>
                  <td>{e.referrer}</td>
                  <td>{e.event_timestamp}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

export function ChurnPredictionPage({ mlMetrics, onNotify }) {
  const [form, setForm] = useState({
    purchase_frequency: 2,
    avg_order_value: 85,
    days_since_last_purchase: 120,
    total_spending: 170,
    return_frequency: 0.1,
    customer_lifetime_days: 200,
  });
  const [result, setResult] = useState(null);
  const [err, setErr] = useState("");

  const handlePredict = async (e) => {
    e.preventDefault();
    setErr("");
    try {
      const res = await api.predictChurn(form);
      setResult(res);
      onNotify?.("Churn prediction saved to persistent history", "success");
    } catch (error) {
      setErr(error.message);
      onNotify?.(error.message, "error");
    }
  };

  const churn = mlMetrics?.churn;
  const importanceData = churn?.feature_importance
    ? Object.entries(churn.feature_importance).map(([feature, importance]) => ({
        feature,
        importance,
      }))
    : [];

  return (
    <div className="page-stack">
      {churn && (
        <div className="kpi-grid">
          <KpiCard title="Best Algorithm" value={churn.best_algorithm} icon={Cpu} />
          <KpiCard title="ROC-AUC" value={churn.best_metrics?.roc_auc} icon={TrendingUp} tone="positive" />
          <KpiCard title="F1 Score" value={churn.best_metrics?.f1_score} icon={Activity} />
          <KpiCard
            title="Precision / Recall"
            value={`${churn.best_metrics?.precision} / ${churn.best_metrics?.recall}`}
            icon={CheckCircle2}
          />
        </div>
      )}

      <div className="chart-grid-2">
        <form className="panel form-stack" onSubmit={handlePredict}>
          <h3>Predict Customer Churn Risk</h3>
          {Object.keys(form).map((key) => (
            <label key={key}>
              {key.replaceAll("_", " ")}
              <input
                type="number"
                step="any"
                value={form[key]}
                onChange={(e) => setForm({ ...form, [key]: Number(e.target.value) })}
              />
            </label>
          ))}
          <button className="btn-primary" type="submit">Run Churn Prediction</button>
          {err && <div className="error-banner">{err}</div>}
          {result && (
            <div className="result-box">
              <strong>Probability:</strong> {(result.churn_probability * 100).toFixed(1)}% |{" "}
              <strong>Risk:</strong> {result.risk_classification} ({result.algorithm})
            </div>
          )}
        </form>

        <div className="panel">
          <h3>Feature Importance</h3>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={importanceData} layout="vertical">
              <CartesianGrid strokeDasharray="3 3" stroke="var(--grid-stroke)" horizontal={false} />
              <XAxis type="number" tick={{ fill: "var(--muted)", fontSize: 11 }} />
              <YAxis type="category" dataKey="feature" width={150} tick={{ fill: "var(--muted)", fontSize: 11 }} />
              <Tooltip />
              <Bar dataKey="importance" fill="#625BFF" radius={[0, 6, 6, 0]} />
            </BarChart>
          </ResponsiveContainer>

          <h3 style={{ marginTop: 18 }}>Model Comparison</h3>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Algorithm</th>
                  <th>ROC-AUC</th>
                  <th>F1</th>
                  <th>Precision</th>
                  <th>Recall</th>
                </tr>
              </thead>
              <tbody>
                {(churn?.model_comparisons || []).map((m) => (
                  <tr key={m.algorithm}>
                    <td>{m.algorithm}</td>
                    <td>{m.metrics.roc_auc}</td>
                    <td>{m.metrics.f1_score}</td>
                    <td>{m.metrics.precision}</td>
                    <td>{m.metrics.recall}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}

export function FraudDetectionPage({ mlMetrics, onNotify }) {
  const [form, setForm] = useState({
    payment_amount: 4500,
    amount_to_customer_avg_ratio: 6.5,
    tx_count_customer: 4,
    time_since_prev_tx_min: 3,
    payment_status: "FAILED",
    payment_method: "CREDIT_CARD",
  });
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);
  const [err, setErr] = useState("");

  useEffect(() => {
    api.mlHistory().then((rows) => {
      setHistory(rows.filter((r) => r.prediction_type === "fraud").slice(0, 8));
    }).catch(() => {});
  }, [result]);

  const handleDetect = async (e) => {
    e.preventDefault();
    setErr("");
    try {
      const res = await api.detectFraud(form);
      setResult(res);
      onNotify?.("Anomaly check completed and persisted", "success");
    } catch (error) {
      setErr(error.message);
      onNotify?.(error.message, "error");
    }
  };

  const fraud = mlMetrics?.fraud;

  return (
    <div className="page-stack">
      {fraud && (
        <div className="kpi-grid">
          <KpiCard title="Transactions Analyzed" value={formatNumber(fraud.total_transactions)} icon={Activity} />
          <KpiCard title="Isolation Forest Flagged" value={formatNumber(fraud.isolation_forest_flagged)} icon={ShieldAlert} tone="warning" />
          <KpiCard title="LOF Flagged" value={formatNumber(fraud.lof_flagged)} icon={AlertTriangle} />
          <KpiCard title="Consensus Flagged" value={formatNumber(fraud.consensus_flagged)} icon={AlertTriangle} tone="danger" />
        </div>
      )}

      <div className="chart-grid-2">
        <form className="panel form-stack" onSubmit={handleDetect}>
          <h3>Score Transaction Anomaly Risk</h3>
          <label>
            Payment Amount ($)
            <input
              type="number"
              step="any"
              value={form.payment_amount}
              onChange={(e) => setForm({ ...form, payment_amount: Number(e.target.value) })}
            />
          </label>
          <label>
            Amount to Customer Avg Ratio
            <input
              type="number"
              step="any"
              value={form.amount_to_customer_avg_ratio}
              onChange={(e) => setForm({ ...form, amount_to_customer_avg_ratio: Number(e.target.value) })}
            />
          </label>
          <label>
            Minutes Since Previous Transaction
            <input
              type="number"
              step="any"
              value={form.time_since_prev_tx_min}
              onChange={(e) => setForm({ ...form, time_since_prev_tx_min: Number(e.target.value) })}
            />
          </label>
          <label>
            Payment Status
            <select
              value={form.payment_status}
              onChange={(e) => setForm({ ...form, payment_status: e.target.value })}
            >
              <option value="SUCCESS">SUCCESS</option>
              <option value="FAILED">FAILED</option>
              <option value="PENDING">PENDING</option>
            </select>
          </label>
          <button className="btn-primary" type="submit">Detect Anomaly</button>
          {err && <div className="error-banner">{err}</div>}
          {result && (
            <div className="result-box">
              <strong>Anomaly Score:</strong> {result.anomaly_score} | <strong>Risk:</strong>{" "}
              {result.risk_classification} | <strong>Flagged:</strong>{" "}
              {result.is_anomalous ? "YES" : "NO"}
            </div>
          )}
        </form>

        <div className="panel">
          <h3>Persisted Detection History</h3>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Amount</th>
                  <th>Score</th>
                  <th>Risk</th>
                  <th>Time</th>
                </tr>
              </thead>
              <tbody>
                {history.length === 0 ? (
                  <tr>
                    <td colSpan={4}>Run a detection check to record persisted anomaly scores.</td>
                  </tr>
                ) : (
                  history.map((h) => (
                    <tr key={h.record_id}>
                      <td>{formatCurrency(h.input.payment_amount)}</td>
                      <td>{h.output.anomaly_score}</td>
                      <td><span className="badge">{h.output.risk_classification}</span></td>
                      <td>{new Date(h.created_at).toLocaleString()}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}

export function RecommendationEnginePage({ mlMetrics, onNotify }) {
  const [customerId, setCustomerId] = useState(1);
  const [topN, setTopN] = useState(5);
  const [recs, setRecs] = useState(null);
  const [err, setErr] = useState("");

  const handleRecommend = async (e) => {
    e.preventDefault();
    setErr("");
    try {
      const res = await api.recommend({ customer_id: customerId, top_n: topN });
      setRecs(res);
      onNotify?.(`Generated ${topN} recommendations for customer #${customerId}`, "success");
    } catch (error) {
      setErr(error.message);
      onNotify?.(error.message, "error");
    }
  };

  const recMeta = mlMetrics?.recommendation;

  return (
    <div className="page-stack">
      {recMeta && (
        <div className="kpi-grid">
          <KpiCard title="Precision@5" value={recMeta.metrics?.precision_at_5} icon={Sparkles} />
          <KpiCard title="Recall@5" value={recMeta.metrics?.recall_at_5} icon={Activity} />
          <KpiCard title="NDCG@5" value={recMeta.metrics?.ndcg_at_5} icon={TrendingUp} tone="positive" />
          <KpiCard title="Catalog Products" value={formatNumber(recMeta.n_products)} icon={Layers} />
        </div>
      )}

      <div className="panel">
        <form className="filter-bar" onSubmit={handleRecommend}>
          <label>
            Customer ID
            <input
              type="number"
              min="1"
              value={customerId}
              onChange={(e) => setCustomerId(Number(e.target.value))}
            />
          </label>
          <label>
            Top N
            <input
              type="number"
              min="1"
              max="20"
              value={topN}
              onChange={(e) => setTopN(Number(e.target.value))}
            />
          </label>
          <button className="btn-primary" type="submit">Generate Recommendations</button>
        </form>
        {err && <div className="error-banner">{err}</div>}
        {recs && (
          <div className="table-wrap">
            <p className="topbar-sub" style={{ marginBottom: 10 }}>
              Strategy: <span className="badge">{recs.strategy}</span>
            </p>
            <table>
              <thead>
                <tr>
                  <th>Product ID</th>
                  <th>Name</th>
                  <th>Category</th>
                  <th>Price</th>
                </tr>
              </thead>
              <tbody>
                {recs.recommendations.map((item) => (
                  <tr key={item.product_id}>
                    <td>{item.product_id}</td>
                    <td>{item.product_name}</td>
                    <td><span className="badge">{item.category}</span></td>
                    <td>{formatCurrency(item.price)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

export function SalesForecastingPage({ mlMetrics }) {
  const [days, setDays] = useState(14);
  const [forecast, setForecast] = useState(null);

  useEffect(() => {
    api.forecast({ days }).then(setForecast).catch(() => {});
  }, [days]);

  const fcMeta = mlMetrics?.forecast;

  return (
    <div className="page-stack">
      {fcMeta && (
        <div className="kpi-grid">
          <KpiCard title="RF Lag MAE" value={formatCurrency(fcMeta.best_metrics?.mae)} icon={Activity} />
          <KpiCard title="RF Lag RMSE" value={formatCurrency(fcMeta.best_metrics?.rmse)} icon={TrendingUp} />
          <KpiCard title="RF Lag MAPE" value={`${fcMeta.best_metrics?.mape}%`} icon={CheckCircle2} />
          <KpiCard
            title="Next 7 Days Forecast"
            value={forecast ? formatCurrency(forecast.next_7_days_total_revenue) : "N/A"}
            icon={TrendingUp}
            tone="positive"
          />
        </div>
      )}

      <div className="panel">
        <div className="panel-header-row">
          <h3>Daily Revenue Forecast</h3>
          <select value={days} onChange={(e) => setDays(Number(e.target.value))}>
            <option value={7}>7 Days</option>
            <option value={14}>14 Days</option>
            <option value={30}>30 Days</option>
          </select>
        </div>
        <ResponsiveContainer width="100%" height={320}>
          <LineChart data={forecast?.daily_forecasts || []}>
            <CartesianGrid strokeDasharray="3 3" stroke="var(--grid-stroke)" vertical={false} />
            <XAxis dataKey="date" tick={{ fontSize: 11, fill: "var(--muted)" }} />
            <YAxis tickFormatter={formatCompactCurrency} tick={{ fontSize: 11, fill: "var(--muted)" }} />
            <Tooltip formatter={(v) => formatCurrency(v)} />
            <Line type="monotone" dataKey="forecast_revenue" stroke="#625BFF" strokeWidth={2.5} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

export function MlModelMonitoringPage({ mlModels, mlDrift }) {
  const modelsMap = mlModels?.models || {};

  return (
    <div className="page-stack">
      <div className="panel">
        <h3>MLflow / Model Registry Versions</h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Model</th>
                <th>Version</th>
                <th>Stage</th>
                <th>Primary Metric</th>
                <th>Dataset Version</th>
                <th>Trained At</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(modelsMap).flatMap(([name, versions]) =>
                versions.map((v) => (
                  <tr key={`${name}-${v.version}`}>
                    <td>{name}</td>
                    <td>v{v.version}</td>
                    <td>
                      <span className={`badge ${v.stage === "Production" ? "success" : ""}`}>
                        {v.stage}
                      </span>
                    </td>
                    <td>
                      {v.primary_metric}: {v.metrics?.[v.primary_metric]}
                    </td>
                    <td>{v.dataset_version}</td>
                    <td>{v.trained_at}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      <div className="panel">
        <h3>Feature Drift Monitoring (PSI) — Status: {mlDrift?.overall_status || "UNKNOWN"}</h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Entity</th>
                <th>Feature</th>
                <th>PSI</th>
                <th>Status</th>
                <th>Reference Mean</th>
                <th>Current Mean</th>
              </tr>
            </thead>
            <tbody>
              {(mlDrift?.features || []).map((f, idx) => (
                <tr key={idx}>
                  <td>{f.entity}</td>
                  <td>{f.feature}</td>
                  <td>{f.psi}</td>
                  <td><span className="badge success">{f.status}</span></td>
                  <td>{f.ref_mean}</td>
                  <td>{f.cur_mean}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

export function DataPipelineMonitoringPage({ pipelineStatus, warehouseStatus }) {
  const dq = pipelineStatus?.data_quality;
  const counts = pipelineStatus?.raw_table_counts || {};
  const totalSourceRows = Object.values(counts).reduce((a, b) => a + Number(b || 0), 0);

  const stages = [
    {
      title: "1. Source Systems",
      detail: "PostgreSQL · Kafka · CSV",
      metric: `${formatNumber(totalSourceRows)} source rows`,
    },
    {
      title: "2. Processing",
      detail: "Apache Spark · Structured Streaming",
      metric: "8 entities validated",
    },
    {
      title: "3. Lakehouse",
      detail: "Bronze → Silver → Gold Delta",
      metric: `${(pipelineStatus?.gold_tables || []).length} Gold tables`,
    },
    {
      title: "4. Orchestration",
      detail: "Airflow (8 DAGs) · Databricks",
      metric: warehouseStatus?.warehouse_status || "UNKNOWN",
    },
  ];

  return (
    <div className="page-stack">
      <div className="kpi-grid">
        <KpiCard
          title="Data Quality Score"
          value={dq ? `${dq.quality_score}%` : "Not run"}
          icon={CheckCircle2}
          tone={dq?.quality_score === 100 ? "positive" : "warning"}
        />
        <KpiCard
          title="Checks Passed"
          value={dq ? `${dq.passed_checks} / ${dq.total_checks}` : "0 / 0"}
          icon={Activity}
        />
        <KpiCard
          title="Gold Tables"
          value={formatNumber((pipelineStatus?.gold_tables || []).length)}
          icon={Database}
        />
        <KpiCard
          title="Warehouse State"
          value={warehouseStatus?.warehouse_status || "UNKNOWN"}
          icon={Layers}
          tone={warehouseStatus?.is_stale ? "warning" : "positive"}
        />
      </div>

      <div className="panel">
        <h3>End-to-End Pipeline Architecture Flow</h3>
        <div className="pipeline-flow">
          {stages.map((st, idx) => (
            <motion.div
              key={st.title}
              className="pipeline-stage"
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: idx * 0.06 }}
            >
              <div className="pipeline-stage-title">{st.title}</div>
              <strong>{st.detail}</strong>
              <span className="badge">{st.metric}</span>
            </motion.div>
          ))}
        </div>
      </div>

      <div className="chart-grid-2">
        <div className="panel">
          <h3>Source Table Row Counts</h3>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Table</th>
                  <th>Rows</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(counts).map(([tbl, cnt]) => (
                  <tr key={tbl}>
                    <td>{tbl}</td>
                    <td>{formatNumber(cnt)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="panel">
          <h3>Data Quality Rule Checks</h3>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Table</th>
                  <th>Rule</th>
                  <th>Status</th>
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                {(dq?.checks || []).map((c, idx) => (
                  <tr key={idx}>
                    <td>{c.table}</td>
                    <td>{c.rule_name}</td>
                    <td>
                      <span className={`badge ${c.passed ? "success" : "danger"}`}>
                        {c.passed ? "PASS" : "FAIL"}
                      </span>
                    </td>
                    <td>{c.details}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
