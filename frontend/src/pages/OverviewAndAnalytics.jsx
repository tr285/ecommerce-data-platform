import { useEffect, useMemo, useState } from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  CreditCard,
  DollarSign,
  Download,
  Package,
  ShoppingCart,
  TrendingUp,
  Users,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../api";
import { KpiCard, LoadingSkeletonGrid } from "../components/UiPrimitives";
import { getDemoPaginatedPayments } from "../dataProvider";
import {
  downloadCsv,
  formatCompactCurrency,
  formatCurrency,
  formatDate,
  formatNumber,
} from "../utils/formatters";

const CHART_COLORS = ["#625BFF", "#22D3EE", "#10B981", "#F59E0B", "#EF4444"];

export function ExecutiveOverviewPage({ summary, sales, methods, mlMetrics, mlDrift }) {
  const kpis = sales?.kpis || {};
  const churnAuc = mlMetrics?.churn?.best_metrics?.roc_auc;
  const fraudFlagged = mlMetrics?.fraud?.isolation_forest_flagged;
  const dailyRev = useMemo(() => sales?.daily_revenue || [], [sales]);

  // Compute period-over-period growth from actual daily revenue halves
  const revGrowth = useMemo(() => {
    if (dailyRev.length < 4) return null;
    const mid = Math.floor(dailyRev.length / 2);
    const firstHalf = dailyRev.slice(0, mid).reduce((a, d) => a + d.total_revenue, 0);
    const secondHalf = dailyRev.slice(mid).reduce((a, d) => a + d.total_revenue, 0);
    if (firstHalf <= 0) return null;
    return (((secondHalf - firstHalf) / firstHalf) * 100).toFixed(1);
  }, [dailyRev]);

  const forecast7d = mlMetrics?.forecast?.forecast_next_days
    ? mlMetrics.forecast.forecast_next_days
        .slice(0, 7)
        .reduce((acc, d) => acc + d.forecast_revenue, 0)
    : null;

  return (
    <div className="page-stack">
      <div className="kpi-grid">
        <KpiCard
          title="Total Revenue"
          value={formatCurrency(kpis.total_revenue)}
          icon={DollarSign}
          trend={revGrowth !== null ? `${Number(revGrowth) >= 0 ? "+" : ""}${revGrowth}%` : undefined}
          subtitle="Gross order volume"
        />
        <KpiCard
          title="Total Orders"
          value={formatNumber(kpis.total_orders)}
          icon={ShoppingCart}
          subtitle="Persisted orders"
        />
        <KpiCard
          title="Active Customers"
          value={formatNumber(kpis.active_customers)}
          icon={Users}
          subtitle="Unique buyers"
        />
        <KpiCard
          title="Avg Order Value"
          value={formatCurrency(kpis.avg_order_value)}
          icon={Package}
          subtitle="Per transaction"
        />
        <KpiCard
          title="Payment Success"
          value={`${summary?.success_rate_percentage ?? 0}%`}
          icon={CheckCircle2}
          tone="positive"
          subtitle={`${formatNumber(summary?.successful_payments)} succeeded`}
        />
        <KpiCard
          title="Churn ROC-AUC"
          value={churnAuc ? churnAuc.toFixed(3) : "Not trained"}
          icon={Activity}
          subtitle="Best classifier"
        />
        <KpiCard
          title="Anomaly Alerts"
          value={fraudFlagged !== undefined ? formatNumber(fraudFlagged) : "N/A"}
          icon={AlertTriangle}
          tone="warning"
          subtitle="Isolation Forest"
        />
        <KpiCard
          title="7-Day Forecast"
          value={forecast7d !== null ? formatCurrency(forecast7d) : "Not trained"}
          icon={TrendingUp}
          subtitle={`Drift: ${mlDrift?.overall_status || "UNKNOWN"}`}
        />
      </div>

      <div className="chart-grid-2">
        <div className="panel">
          <h3>Revenue Over Time</h3>
          <ResponsiveContainer width="100%" height={300}>
            <AreaChart data={dailyRev}>
              <defs>
                <linearGradient id="revGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#625BFF" stopOpacity={0.35} />
                  <stop offset="95%" stopColor="#625BFF" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--grid-stroke)" vertical={false} />
              <XAxis dataKey="order_day" tick={{ fontSize: 11, fill: "var(--muted)" }} minTickGap={30} />
              <YAxis tickFormatter={formatCompactCurrency} tick={{ fontSize: 11, fill: "var(--muted)" }} />
              <Tooltip formatter={(v) => formatCurrency(v)} />
              <Area
                type="monotone"
                dataKey="total_revenue"
                stroke="#625BFF"
                strokeWidth={2.5}
                fill="url(#revGrad)"
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>

        <div className="panel">
          <h3>Orders Over Time</h3>
          <ResponsiveContainer width="100%" height={300}>
            <LineChart data={dailyRev}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--grid-stroke)" vertical={false} />
              <XAxis dataKey="order_day" tick={{ fontSize: 11, fill: "var(--muted)" }} minTickGap={30} />
              <YAxis tick={{ fontSize: 11, fill: "var(--muted)" }} />
              <Tooltip />
              <Line
                type="monotone"
                dataKey="total_orders"
                stroke="#22D3EE"
                strokeWidth={2.5}
                dot={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>

        <div className="panel">
          <h3>Revenue by Category</h3>
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={sales?.by_category || []}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--grid-stroke)" vertical={false} />
              <XAxis dataKey="category" tick={{ fontSize: 11, fill: "var(--muted)" }} />
              <YAxis tickFormatter={formatCompactCurrency} tick={{ fontSize: 11, fill: "var(--muted)" }} />
              <Tooltip formatter={(v) => formatCurrency(v)} />
              <Bar dataKey="revenue" fill="#625BFF" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="panel">
          <h3>Payment Method Distribution</h3>
          <ResponsiveContainer width="100%" height={280}>
            <PieChart>
              <Pie
                data={methods || []}
                dataKey="total_payment_amount"
                nameKey="payment_method"
                outerRadius={100}
                innerRadius={56}
                paddingAngle={3}
              >
                {(methods || []).map((_, idx) => (
                  <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                ))}
              </Pie>
              <Tooltip formatter={(v) => formatCurrency(v)} />
              <Legend />
            </PieChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}

export function RevenueAnalyticsPage({ demoSales = null }) {
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [granularity, setGranularity] = useState("daily");
  const [fetchedData, setFetchedData] = useState(null);
  const [loading, setLoading] = useState(!demoSales);

  useEffect(() => {
    if (demoSales) return undefined;
    let active = true;
    api
      .sales(startDate, endDate)
      .then((res) => active && setFetchedData(res))
      .finally(() => active && setLoading(false));
    return () => {
      active = false;
    };
  }, [startDate, endDate, demoSales]);

  const data = demoSales || fetchedData;

  const seriesData = useMemo(() => {
    const raw = data?.daily_revenue || [];
    if (granularity === "daily") return raw;

    const buckets = new Map();
    for (const row of raw) {
      const d = new Date(row.order_day);
      let key = row.order_day;
      if (granularity === "monthly") {
        key = row.order_day.slice(0, 7);
      } else if (granularity === "weekly") {
        const day = d.getUTCDay();
        const diff = d.getUTCDate() - day;
        const weekStart = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), diff));
        key = weekStart.toISOString().slice(0, 10);
      }
      const prev = buckets.get(key) || { order_day: key, total_revenue: 0, total_orders: 0 };
      prev.total_revenue += row.total_revenue;
      prev.total_orders += row.total_orders;
      buckets.set(key, prev);
    }
    return Array.from(buckets.values()).map((r) => ({
      ...r,
      total_revenue: Math.round(r.total_revenue * 100) / 100,
    }));
  }, [data, granularity]);

  if (loading && !data) return <LoadingSkeletonGrid count={3} />;

  return (
    <div className="page-stack">
      <div className="panel filter-bar">
        <label>
          Start Date
          <input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} />
        </label>
        <label>
          End Date
          <input type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} />
        </label>
        <label>
          Granularity
          <select value={granularity} onChange={(e) => setGranularity(e.target.value)}>
            <option value="daily">Daily</option>
            <option value="weekly">Weekly</option>
            <option value="monthly">Monthly</option>
          </select>
        </label>
        <button
          className="btn-secondary"
          onClick={() => {
            setStartDate("");
            setEndDate("");
          }}
        >
          Reset
        </button>
        <button
          className="btn-primary"
          onClick={() => downloadCsv(`revenue_${granularity}.csv`, seriesData)}
        >
          <Download size={14} /> Export CSV
        </button>
      </div>

      <div className="chart-grid-2">
        <div className="panel">
          <h3>Revenue ({granularity})</h3>
          <ResponsiveContainer width="100%" height={320}>
            <AreaChart data={seriesData}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--grid-stroke)" vertical={false} />
              <XAxis dataKey="order_day" tick={{ fontSize: 11, fill: "var(--muted)" }} minTickGap={25} />
              <YAxis tickFormatter={formatCompactCurrency} tick={{ fontSize: 11, fill: "var(--muted)" }} />
              <Tooltip formatter={(v) => formatCurrency(v)} />
              <Area type="monotone" dataKey="total_revenue" stroke="#625BFF" fill="rgba(98,91,255,0.18)" />
            </AreaChart>
          </ResponsiveContainer>
        </div>

        <div className="panel">
          <h3>Order Status Revenue Breakdown</h3>
          <ResponsiveContainer width="100%" height={320}>
            <PieChart>
              <Pie
                data={data?.by_status || []}
                dataKey="total_revenue"
                nameKey="status"
                outerRadius={105}
                innerRadius={58}
                label
              >
                {(data?.by_status || []).map((_, idx) => (
                  <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                ))}
              </Pie>
              <Tooltip formatter={(v) => formatCurrency(v)} />
              <Legend />
            </PieChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}

export function CustomerAnalyticsPage() {
  const [search, setSearch] = useState("");
  const [segment, setSegment] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState({ total: 0, items: [], segments: [] });

  useEffect(() => {
    let active = true;
    api.customers({ page, pageSize: 12, search, segment }).then((res) => active && setData(res));
    return () => {
      active = false;
    };
  }, [page, search, segment]);

  return (
    <div className="page-stack">
      <div className="chart-grid-2">
        <div className="panel">
          <h3>Customers by Segment</h3>
          <ResponsiveContainer width="100%" height={250}>
            <BarChart data={data.segments || []}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--grid-stroke)" vertical={false} />
              <XAxis dataKey="segment" tick={{ fill: "var(--muted)" }} />
              <YAxis tick={{ fill: "var(--muted)" }} />
              <Tooltip />
              <Bar dataKey="count" fill="#625BFF" name="Customers" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="panel">
          <h3>Average Lifetime Spend by Segment</h3>
          <ResponsiveContainer width="100%" height={250}>
            <BarChart data={data.segments || []}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--grid-stroke)" vertical={false} />
              <XAxis dataKey="segment" tick={{ fill: "var(--muted)" }} />
              <YAxis tickFormatter={formatCompactCurrency} tick={{ fill: "var(--muted)" }} />
              <Tooltip formatter={(v) => formatCurrency(v)} />
              <Bar dataKey="avg_spend" fill="#10B981" name="Avg Spend" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="panel">
        <div className="filter-bar">
          <input
            type="text"
            placeholder="Search name or email..."
            value={search}
            onChange={(e) => {
              setPage(1);
              setSearch(e.target.value);
            }}
          />
          <select
            value={segment}
            onChange={(e) => {
              setPage(1);
              setSegment(e.target.value);
            }}
          >
            <option value="">All Segments</option>
            <option value="VIP">VIP</option>
            <option value="Regular">Regular</option>
            <option value="Occasional">Occasional</option>
            <option value="At-Risk">At-Risk</option>
          </select>
          <button
            className="btn-secondary"
            onClick={() => downloadCsv("customers_page.csv", data.items)}
          >
            <Download size={14} /> Export Page
          </button>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Name</th>
                <th>Email</th>
                <th>Segment</th>
                <th>Orders</th>
                <th>Total Spend</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((c) => (
                <tr key={c.customer_id}>
                  <td>{c.customer_id}</td>
                  <td>{`${c.first_name} ${c.last_name}`}</td>
                  <td>{c.email}</td>
                  <td><span className="badge">{c.segment}</span></td>
                  <td>{c.total_orders}</td>
                  <td>{formatCurrency(c.total_spending)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="pagination">
          <button className="btn-secondary" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
            Previous
          </button>
          <span>
            Page {page} of {Math.max(1, Math.ceil(data.total / 12))} ({formatNumber(data.total)} total)
          </span>
          <button className="btn-secondary" disabled={page * 12 >= data.total} onClick={() => setPage((p) => p + 1)}>
            Next
          </button>
        </div>
      </div>
    </div>
  );
}

export function ProductAnalyticsPage() {
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState({ total: 0, items: [] });

  useEffect(() => {
    let active = true;
    api.products({ page, pageSize: 12, search, category }).then((res) => active && setData(res));
    return () => {
      active = false;
    };
  }, [page, search, category]);

  return (
    <div className="page-stack">
      <div className="panel">
        <div className="filter-bar">
          <input
            type="text"
            placeholder="Search products..."
            value={search}
            onChange={(e) => {
              setPage(1);
              setSearch(e.target.value);
            }}
          />
          <select
            value={category}
            onChange={(e) => {
              setPage(1);
              setCategory(e.target.value);
            }}
          >
            <option value="">All Categories</option>
            <option value="Electronics">Electronics</option>
            <option value="Clothing">Clothing</option>
            <option value="Home">Home</option>
            <option value="Books">Books</option>
            <option value="Sports">Sports</option>
          </select>
          <button
            className="btn-secondary"
            onClick={() => downloadCsv("products_page.csv", data.items)}
          >
            <Download size={14} /> Export Page
          </button>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Product</th>
                <th>Category</th>
                <th>Price</th>
                <th>Stock</th>
                <th>Units Sold</th>
                <th>Avg Rating</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((p) => (
                <tr key={p.product_id}>
                  <td>{p.product_id}</td>
                  <td>{p.product_name}</td>
                  <td><span className="badge">{p.category}</span></td>
                  <td>{formatCurrency(p.price)}</td>
                  <td>
                    <span className={`badge ${p.stock_quantity < 30 ? "warning" : "success"}`}>
                      {p.stock_quantity}
                    </span>
                  </td>
                  <td>{p.units_sold ?? 0}</td>
                  <td>{p.avg_rating ?? "N/A"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="pagination">
          <button className="btn-secondary" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
            Previous
          </button>
          <span>
            Page {page} ({formatNumber(data.total)} products)
          </span>
          <button className="btn-secondary" disabled={page * 12 >= data.total} onClick={() => setPage((p) => p + 1)}>
            Next
          </button>
        </div>
      </div>
    </div>
  );
}

export function PaymentAnalyticsPage({ summary, methods, daily, demoRecords = null }) {
  const [page, setPage] = useState(1);
  const [method, setMethod] = useState("");
  const [status, setStatus] = useState("");
  const [fetchedRows, setFetchedRows] = useState({ total: 0, items: [] });

  useEffect(() => {
    if (demoRecords) return undefined;
    let active = true;
    api.payments({ page, pageSize: 10, method, status }).then((res) => active && setFetchedRows(res));
    return () => {
      active = false;
    };
  }, [page, method, status, demoRecords]);

  const rows = useMemo(
    () =>
      demoRecords
        ? getDemoPaginatedPayments(demoRecords, { page, pageSize: 10, method, status })
        : fetchedRows,
    [demoRecords, page, method, status, fetchedRows]
  );

  return (
    <div className="page-stack">
      <div className="kpi-grid">
        <KpiCard title="Total Payments" value={formatNumber(summary?.total_payments)} icon={CreditCard} />
        <KpiCard title="Total Volume" value={formatCurrency(summary?.total_payment_amount)} icon={DollarSign} />
        <KpiCard title="Successful" value={formatNumber(summary?.successful_payments)} icon={CheckCircle2} tone="positive" />
        <KpiCard title="Failed" value={formatNumber(summary?.failed_payments)} icon={AlertTriangle} tone="danger" />
        <KpiCard title="Success Rate" value={`${summary?.success_rate_percentage ?? 0}%`} icon={TrendingUp} tone="positive" />
      </div>

      <div className="chart-grid-2">
        <div className="panel">
          <h3>Revenue by Payment Method</h3>
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={methods}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--grid-stroke)" vertical={false} />
              <XAxis dataKey="payment_method" tick={{ fontSize: 11, fill: "var(--muted)" }} />
              <YAxis tickFormatter={formatCompactCurrency} tick={{ fontSize: 11, fill: "var(--muted)" }} />
              <Tooltip formatter={(v) => formatCurrency(v)} />
              <Bar dataKey="total_payment_amount" fill="#625BFF" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="panel">
          <h3>Daily Payment Success Rate</h3>
          <ResponsiveContainer width="100%" height={280}>
            <LineChart data={daily}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--grid-stroke)" vertical={false} />
              <XAxis dataKey="payment_date" tick={{ fontSize: 11, fill: "var(--muted)" }} minTickGap={30} />
              <YAxis domain={[0, 100]} tickFormatter={(v) => `${v}%`} tick={{ fill: "var(--muted)" }} />
              <Tooltip formatter={(v) => `${v}%`} labelFormatter={formatDate} />
              <Line type="monotone" dataKey="success_rate_percentage" stroke="#10B981" strokeWidth={2.5} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="panel">
        <div className="filter-bar">
          <select value={method} onChange={(e) => { setPage(1); setMethod(e.target.value); }}>
            <option value="">All Methods</option>
            <option value="CREDIT_CARD">CREDIT_CARD</option>
            <option value="DEBIT_CARD">DEBIT_CARD</option>
            <option value="UPI">UPI</option>
            <option value="NET_BANKING">NET_BANKING</option>
            <option value="WALLET">WALLET</option>
          </select>
          <select value={status} onChange={(e) => { setPage(1); setStatus(e.target.value); }}>
            <option value="">All Statuses</option>
            <option value="SUCCESS">SUCCESS</option>
            <option value="FAILED">FAILED</option>
            <option value="PENDING">PENDING</option>
          </select>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Payment ID</th>
                <th>Order ID</th>
                <th>Method</th>
                <th>Status</th>
                <th>Amount</th>
                <th>Timestamp</th>
              </tr>
            </thead>
            <tbody>
              {rows.items.map((p) => (
                <tr key={p.payment_id}>
                  <td>{p.payment_id}</td>
                  <td>{p.order_id}</td>
                  <td>{p.payment_method}</td>
                  <td>
                    <span
                      className={`badge ${
                        p.payment_status === "SUCCESS"
                          ? "success"
                          : p.payment_status === "FAILED"
                          ? "danger"
                          : "warning"
                      }`}
                    >
                      {p.payment_status}
                    </span>
                  </td>
                  <td>{formatCurrency(p.payment_amount)}</td>
                  <td>{p.payment_timestamp}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="pagination">
          <button className="btn-secondary" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>Previous</button>
          <span>Page {page} ({formatNumber(rows.total)} payments)</span>
          <button className="btn-secondary" disabled={page * 10 >= rows.total} onClick={() => setPage((p) => p + 1)}>Next</button>
        </div>
      </div>
    </div>
  );
}
