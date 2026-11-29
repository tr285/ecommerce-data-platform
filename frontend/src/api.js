const API_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";
const DEFAULT_TIMEOUT_MS = 15000;

async function request(path, options = {}, retries = 1) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), options.timeoutMs || DEFAULT_TIMEOUT_MS);

  try {
    const res = await fetch(`${API_URL}${path}`, {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      signal: controller.signal,
      ...options,
    });
    if (!res.ok) {
      const text = await res.text();
      throw new Error(text || `API error ${res.status}`);
    }
    return await res.json();
  } catch (err) {
    if (retries > 0 && err.name !== "AbortError") {
      return request(path, options, retries - 1);
    }
    throw err;
  } finally {
    clearTimeout(timer);
  }
}

export const api = {
  baseUrl: API_URL,
  health: () => request("/api/health"),
  summary: () => request("/api/summary"),
  paymentMethods: () => request("/api/payment-methods"),
  dailyPayments: () => request("/api/daily-payments"),
  sales: (startDate = "", endDate = "") => {
    const params = new URLSearchParams();
    if (startDate) params.set("start_date", startDate);
    if (endDate) params.set("end_date", endDate);
    const qs = params.toString();
    return request(`/api/sales${qs ? `?${qs}` : ""}`);
  },
  customers: ({ page = 1, pageSize = 15, search = "", segment = "" } = {}) =>
    request(
      `/api/customers?page=${page}&page_size=${pageSize}&search=${encodeURIComponent(search)}&segment=${encodeURIComponent(segment)}`
    ),
  products: ({ page = 1, pageSize = 15, search = "", category = "" } = {}) =>
    request(
      `/api/products?page=${page}&page_size=${pageSize}&search=${encodeURIComponent(search)}&category=${encodeURIComponent(category)}`
    ),
  orders: ({ page = 1, pageSize = 15, status = "" } = {}) =>
    request(`/api/orders?page=${page}&page_size=${pageSize}&status=${encodeURIComponent(status)}`),
  payments: ({ page = 1, pageSize = 15, method = "", status = "" } = {}) =>
    request(
      `/api/payments?page=${page}&page_size=${pageSize}&method=${encodeURIComponent(method)}&status=${encodeURIComponent(status)}`
    ),
  recentEvents: (limit = 25) => request(`/api/events/recent?limit=${limit}`),
  pipelineStatus: () => request("/api/pipeline/status"),
  warehouseStatus: () => request("/api/warehouse/status"),
  refreshDashboard: () =>
    request("/api/dashboard/refresh", { method: "POST", timeoutMs: 45000 }, 0),
  latestSnapshots: () => request("/api/snapshots/latest"),
  predictChurn: (payload) =>
    request("/api/ml/churn/predict", { method: "POST", body: JSON.stringify(payload) }, 0),
  detectFraud: (payload) =>
    request("/api/ml/fraud/detect", { method: "POST", body: JSON.stringify(payload) }, 0),
  recommend: (payload) =>
    request("/api/ml/recommend", { method: "POST", body: JSON.stringify(payload) }, 0),
  forecast: (payload) =>
    request("/api/ml/forecast", { method: "POST", body: JSON.stringify(payload) }, 0),
  mlModels: () => request("/api/ml/models"),
  mlMetrics: () => request("/api/ml/metrics"),
  mlDrift: () => request("/api/ml/drift"),
  mlHistory: () => request("/api/ml/history"),
};
