import { api } from "./api";

export const DATA_SOURCES = {
  LIVE: "LIVE",
  CACHED: "CACHED",
  DEMO: "DEMO",
  ERROR: "ERROR",
};

export const SOURCE_LABELS = {
  [DATA_SOURCES.LIVE]: "CONNECTED — LIVE DATA",
  [DATA_SOURCES.CACHED]: "OFFLINE — LAST SUCCESSFUL SNAPSHOT",
  [DATA_SOURCES.DEMO]: "DEMO MODE — SYNTHETIC SAMPLE DATA (5,000 RECORDS)",
  [DATA_SOURCES.ERROR]: "DATA UNAVAILABLE — PLEASE RETRY",
};

const SNAPSHOT_STORAGE_KEY = "ec_last_successful_snapshot_v1";

export function readLastSnapshot() {
  try {
    const raw = localStorage.getItem(SNAPSHOT_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (!parsed || !parsed.summary) return null;
    return parsed;
  } catch {
    return null;
  }
}

export function saveLastSnapshot(snapshot) {
  try {
    localStorage.setItem(SNAPSHOT_STORAGE_KEY, JSON.stringify(snapshot));
  } catch {
    // Ignore storage quota errors
  }
}

export async function loadDemoRecords(fetchImpl = fetch) {
  const res = await fetchImpl("/demo/payments_5000.json");
  if (!res.ok) {
    throw new Error(`Failed to load demo dataset (${res.status})`);
  }
  const records = await res.json();
  if (!Array.isArray(records) || records.length !== 5000) {
    throw new Error(`Expected 5,000 demo records, got ${Array.isArray(records) ? records.length : 0}`);
  }
  return records;
}

export function computeAnalyticsFromRecords(records) {
  const total = records.length;
  let successful = 0;
  let failed = 0;
  let pending = 0;
  let refunded = 0;
  let totalAmount = 0;
  let successfulAmount = 0;
  let failedAmount = 0;

  const uniqueCustomers = new Set();
  const uniqueOrders = new Set();
  const byMethod = new Map();
  const byDate = new Map();
  const byCategory = new Map();
  const byRegion = new Map();
  const byStatus = new Map();

  for (const r of records) {
    const amt = Number(r.amount) || 0;
    const status = r.payment_status;
    const method = r.payment_method;
    const day = String(r.transaction_timestamp).slice(0, 10);
    const cat = r.product_category || "Other";
    const reg = r.region || "Unknown";

    totalAmount += amt;
    uniqueCustomers.add(r.customer_id);
    uniqueOrders.add(r.order_id);

    if (status === "SUCCESS") {
      successful += 1;
      successfulAmount += amt;
    } else if (status === "FAILED") {
      failed += 1;
      failedAmount += amt;
    } else if (status === "PENDING") {
      pending += 1;
    } else if (status === "REFUNDED") {
      refunded += 1;
    }

    // Method aggregation
    const m = byMethod.get(method) || {
      payment_method: method,
      total_payments: 0,
      total_payment_amount: 0,
      successful_payments: 0,
    };
    m.total_payments += 1;
    m.total_payment_amount += amt;
    if (status === "SUCCESS") m.successful_payments += 1;
    byMethod.set(method, m);

    // Date aggregation
    const d = byDate.get(day) || {
      payment_date: day,
      order_day: day,
      total_payments: 0,
      total_orders: 0,
      total_payment_amount: 0,
      total_revenue: 0,
      successful_payments: 0,
    };
    d.total_payments += 1;
    d.total_orders += 1;
    d.total_payment_amount += amt;
    d.total_revenue += amt;
    if (status === "SUCCESS") d.successful_payments += 1;
    byDate.set(day, d);

    // Category aggregation
    const c = byCategory.get(cat) || { category: cat, units_sold: 0, revenue: 0 };
    c.units_sold += Number(r.quantity) || 1;
    c.revenue += amt;
    byCategory.set(cat, c);

    // Region aggregation
    const rg = byRegion.get(reg) || { region: reg, transactions: 0, revenue: 0 };
    rg.transactions += 1;
    rg.revenue += amt;
    byRegion.set(reg, rg);

    // Status aggregation
    const st = byStatus.get(status) || { status, total_orders: 0, total_revenue: 0 };
    st.total_orders += 1;
    st.total_revenue += amt;
    byStatus.set(status, st);
  }

  const round2 = (n) => Math.round(n * 100) / 100;

  const summary = {
    total_payments: total,
    total_payment_amount: round2(totalAmount),
    successful_payments: successful,
    failed_payments: failed,
    pending_payments: pending,
    refunded_payments: refunded,
    successful_payment_amount: round2(successfulAmount),
    failed_payment_amount: round2(failedAmount),
    success_rate_percentage: total ? round2((successful / total) * 100) : 0,
  };

  const methods = Array.from(byMethod.values())
    .map((m) => ({
      ...m,
      total_payment_amount: round2(m.total_payment_amount),
      success_rate_percentage: m.total_payments
        ? round2((m.successful_payments / m.total_payments) * 100)
        : 0,
    }))
    .sort((a, b) => b.total_payment_amount - a.total_payment_amount);

  const daily = Array.from(byDate.values())
    .map((d) => ({
      ...d,
      total_payment_amount: round2(d.total_payment_amount),
      total_revenue: round2(d.total_revenue),
      success_rate_percentage: d.total_payments
        ? round2((d.successful_payments / d.total_payments) * 100)
        : 0,
    }))
    .sort((a, b) => a.payment_date.localeCompare(b.payment_date));

  const sales = {
    kpis: {
      total_revenue: round2(totalAmount),
      total_orders: uniqueOrders.size,
      active_customers: uniqueCustomers.size,
      avg_order_value: total ? round2(totalAmount / total) : 0,
    },
    daily_revenue: daily,
    by_category: Array.from(byCategory.values()).map((c) => ({
      ...c,
      revenue: round2(c.revenue),
    })),
    by_region: Array.from(byRegion.values()).map((rg) => ({
      ...rg,
      revenue: round2(rg.revenue),
    })),
    by_status: Array.from(byStatus.values()).map((st) => ({
      ...st,
      total_revenue: round2(st.total_revenue),
    })),
  };

  return { summary, methods, daily, sales };
}

export function getDemoPaginatedPayments(records, { page = 1, pageSize = 10, method = "", status = "" } = {}) {
  let filtered = records;
  if (method) {
    filtered = filtered.filter((r) => r.payment_method.toLowerCase() === method.toLowerCase());
  }
  if (status) {
    filtered = filtered.filter((r) => r.payment_status.toLowerCase() === status.toLowerCase());
  }
  const total = filtered.length;
  const start = (page - 1) * pageSize;
  const items = filtered.slice(start, start + pageSize).map((r) => ({
    payment_id: r.payment_id,
    order_id: r.order_id,
    payment_method: r.payment_method,
    payment_status: r.payment_status,
    payment_amount: r.amount,
    payment_timestamp: r.transaction_timestamp,
    region: r.region,
    product_category: r.product_category,
    is_anomaly: r.is_anomaly,
  }));
  return { total, page, page_size: pageSize, items };
}

export async function loadDashboardData({
  apiClient = api,
  loadDemoFn = loadDemoRecords,
  cachedSnapshot = readLastSnapshot(),
} = {}) {
  try {
    const [sumRes, methRes, dailyRes, salesRes, modRes, metRes, driftRes, pipeRes, whRes] =
      await Promise.all([
        apiClient.summary(),
        apiClient.paymentMethods(),
        apiClient.dailyPayments(),
        apiClient.sales(),
        apiClient.mlModels().catch(() => null),
        apiClient.mlMetrics().catch(() => null),
        apiClient.mlDrift().catch(() => null),
        apiClient.pipelineStatus().catch(() => null),
        apiClient.warehouseStatus().catch(() => ({ warehouse_status: "LOCAL_MODE", is_stale: false })),
      ]);

    if (!Array.isArray(sumRes) || sumRes.length === 0 || typeof sumRes[0]?.total_payments !== "number") {
      throw new Error("Invalid summary payload from backend API");
    }

    const isBackendCached = Boolean(whRes?.is_stale);
    const source = isBackendCached ? DATA_SOURCES.CACHED : DATA_SOURCES.LIVE;
    const payload = {
      source,
      sourceLabel: SOURCE_LABELS[source],
      isSynthetic: false,
      totalRecords: sumRes[0].total_payments,
      summary: sumRes[0],
      methods: methRes || [],
      daily: dailyRes || [],
      sales: salesRes || null,
      mlModels: modRes,
      mlMetrics: metRes,
      mlDrift: driftRes,
      pipelineStatus: pipeRes,
      warehouseStatus: whRes,
      demoRecords: null,
      lastRefresh: whRes?.last_successful_refresh || new Date().toISOString(),
    };

    if (source === DATA_SOURCES.LIVE) {
      saveLastSnapshot(payload);
    }
    return payload;
  } catch (err) {
    // Priority 2: Last successful cached snapshot
    if (cachedSnapshot && cachedSnapshot.summary) {
      return {
        ...cachedSnapshot,
        source: DATA_SOURCES.CACHED,
        sourceLabel: SOURCE_LABELS[DATA_SOURCES.CACHED],
        isSynthetic: false,
        warehouseStatus: {
          warehouse_status: "OFFLINE",
          is_stale: true,
          last_error: err.message,
        },
      };
    }

    // Priority 3: Deterministic 5,000-record synthetic demo dataset
    try {
      const records = await loadDemoFn();
      const computed = computeAnalyticsFromRecords(records);
      return {
        source: DATA_SOURCES.DEMO,
        sourceLabel: SOURCE_LABELS[DATA_SOURCES.DEMO],
        isSynthetic: true,
        totalRecords: records.length,
        summary: computed.summary,
        methods: computed.methods,
        daily: computed.daily,
        sales: computed.sales,
        mlModels: null,
        mlMetrics: null,
        mlDrift: null,
        pipelineStatus: null,
        warehouseStatus: {
          warehouse_status: "OFFLINE",
          is_stale: true,
          snapshot_status: "DEMO_FALLBACK",
          last_error: err.message,
        },
        demoRecords: records,
        lastRefresh: new Date().toISOString(),
      };
    } catch (demoErr) {
      return {
        source: DATA_SOURCES.ERROR,
        sourceLabel: SOURCE_LABELS[DATA_SOURCES.ERROR],
        isSynthetic: false,
        totalRecords: 0,
        summary: null,
        methods: [],
        daily: [],
        sales: null,
        demoRecords: null,
        error: demoErr.message || err.message,
        lastRefresh: null,
      };
    }
  }
}
