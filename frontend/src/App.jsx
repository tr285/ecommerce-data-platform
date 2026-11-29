import { lazy, Suspense, useEffect, useState } from "react";
import { AnimatePresence, MotionConfig, motion } from "framer-motion";
import { AlertTriangle } from "lucide-react";
import "./App.css";
import { api } from "./api";
import { Sidebar } from "./components/Sidebar";
import { ALL_NAV_ITEMS } from "./components/navConfig";
import { Topbar } from "./components/Topbar";
import { LoadingSkeletonGrid, ToastContainer } from "./components/UiPrimitives";

const ExecutiveOverviewPage = lazy(() =>
  import("./pages/OverviewAndAnalytics").then((m) => ({ default: m.ExecutiveOverviewPage }))
);
const RevenueAnalyticsPage = lazy(() =>
  import("./pages/OverviewAndAnalytics").then((m) => ({ default: m.RevenueAnalyticsPage }))
);
const CustomerAnalyticsPage = lazy(() =>
  import("./pages/OverviewAndAnalytics").then((m) => ({ default: m.CustomerAnalyticsPage }))
);
const ProductAnalyticsPage = lazy(() =>
  import("./pages/OverviewAndAnalytics").then((m) => ({ default: m.ProductAnalyticsPage }))
);
const PaymentAnalyticsPage = lazy(() =>
  import("./pages/OverviewAndAnalytics").then((m) => ({ default: m.PaymentAnalyticsPage }))
);
const RealTimeEventsPage = lazy(() =>
  import("./pages/MlAndMonitoring").then((m) => ({ default: m.RealTimeEventsPage }))
);
const ChurnPredictionPage = lazy(() =>
  import("./pages/MlAndMonitoring").then((m) => ({ default: m.ChurnPredictionPage }))
);
const FraudDetectionPage = lazy(() =>
  import("./pages/MlAndMonitoring").then((m) => ({ default: m.FraudDetectionPage }))
);
const RecommendationEnginePage = lazy(() =>
  import("./pages/MlAndMonitoring").then((m) => ({ default: m.RecommendationEnginePage }))
);
const SalesForecastingPage = lazy(() =>
  import("./pages/MlAndMonitoring").then((m) => ({ default: m.SalesForecastingPage }))
);
const MlModelMonitoringPage = lazy(() =>
  import("./pages/MlAndMonitoring").then((m) => ({ default: m.MlModelMonitoringPage }))
);
const DataPipelineMonitoringPage = lazy(() =>
  import("./pages/MlAndMonitoring").then((m) => ({ default: m.DataPipelineMonitoringPage }))
);
const SettingsPage = lazy(() =>
  import("./pages/SystemPages").then((m) => ({ default: m.SettingsPage }))
);
const DocumentationPage = lazy(() =>
  import("./pages/SystemPages").then((m) => ({ default: m.DocumentationPage }))
);

export default function App() {
  const [activePage, setActivePage] = useState("overview");
  const [theme, setTheme] = useState(() => localStorage.getItem("ec_theme") || "light");
  const [collapsed, setCollapsed] = useState(
    () => localStorage.getItem("ec_sidebar_collapsed") === "true"
  );
  const [mobileOpen, setMobileOpen] = useState(false);

  const [summary, setSummary] = useState(null);
  const [methods, setMethods] = useState([]);
  const [daily, setDaily] = useState([]);
  const [sales, setSales] = useState(null);
  const [mlModels, setMlModels] = useState(null);
  const [mlMetrics, setMlMetrics] = useState(null);
  const [mlDrift, setMlDrift] = useState(null);
  const [pipelineStatus, setPipelineStatus] = useState(null);
  const [warehouseStatus, setWarehouseStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [lastUpdated, setLastUpdated] = useState(null);
  const [toasts, setToasts] = useState([]);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("ec_theme", theme);
  }, [theme]);

  useEffect(() => {
    localStorage.setItem("ec_sidebar_collapsed", String(collapsed));
  }, [collapsed]);

  function notify(message, type = "info") {
    const id = Date.now() + Math.random();
    setToasts((prev) => [...prev, { id, message, type }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 3500);
  }

  async function fetchDashboard() {
    const [sumRes, methRes, dailyRes, salesRes, modRes, metRes, driftRes, pipeRes, whRes] =
      await Promise.all([
        api.summary(),
        api.paymentMethods(),
        api.dailyPayments(),
        api.sales(),
        api.mlModels(),
        api.mlMetrics(),
        api.mlDrift(),
        api.pipelineStatus(),
        api.warehouseStatus(),
      ]);

    setSummary(sumRes[0] || null);
    setMethods(methRes || []);
    setDaily(dailyRes || []);
    setSales(salesRes || null);
    setMlModels(modRes || null);
    setMlMetrics(metRes || null);
    setMlDrift(driftRes || null);
    setPipelineStatus(pipeRes || null);
    setWarehouseStatus(whRes || null);
    setLastUpdated(new Date());
  }

  async function loadAll(wakeWarehouse = false) {
    setLoading(true);
    setError("");
    try {
      if (wakeWarehouse) {
        await api.refreshDashboard();
        notify("Warehouse snapshot synchronized", "success");
      } else {
        notify("Dashboard reloaded", "info");
      }
      await fetchDashboard();
    } catch (err) {
      setError(err.message || "Unable to connect to the FastAPI backend.");
      notify("API sync failed — showing persisted data if available", "warning");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    let active = true;
    Promise.all([
      api.summary(),
      api.paymentMethods(),
      api.dailyPayments(),
      api.sales(),
      api.mlModels(),
      api.mlMetrics(),
      api.mlDrift(),
      api.pipelineStatus(),
      api.warehouseStatus(),
    ])
      .then(([sumRes, methRes, dailyRes, salesRes, modRes, metRes, driftRes, pipeRes, whRes]) => {
        if (!active) return;
        setSummary(sumRes[0] || null);
        setMethods(methRes || []);
        setDaily(dailyRes || []);
        setSales(salesRes || null);
        setMlModels(modRes || null);
        setMlMetrics(metRes || null);
        setMlDrift(driftRes || null);
        setPipelineStatus(pipeRes || null);
        setWarehouseStatus(whRes || null);
        setLastUpdated(new Date());
      })
      .catch((err) => active && setError(err.message || "Unable to connect to the FastAPI backend."))
      .finally(() => active && setLoading(false));
    return () => {
      active = false;
    };
  }, []);

  const currentTitle = ALL_NAV_ITEMS.find((p) => p.id === activePage)?.label || "Executive Overview";

  return (
    <MotionConfig reducedMotion="user">
      <div className="app-shell">
        <Sidebar
          activePage={activePage}
          onSelectPage={setActivePage}
          collapsed={collapsed}
          onToggleCollapse={() => setCollapsed((c) => !c)}
          mobileOpen={mobileOpen}
          onCloseMobile={() => setMobileOpen(false)}
        />

        <div className="workspace">
          <Topbar
            title={currentTitle}
            theme={theme}
            onToggleTheme={() => setTheme((t) => (t === "dark" ? "light" : "dark"))}
            warehouseStatus={warehouseStatus}
            lastUpdated={lastUpdated}
            loading={loading}
            onReload={() => loadAll(false)}
            onWakeSync={() => loadAll(true)}
            onOpenMobileMenu={() => setMobileOpen(true)}
          />

          <main className="content-area">
            {warehouseStatus?.is_stale && (
              <div className="stale-banner">
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <AlertTriangle size={16} />
                  <span>
                    <strong>Cached Snapshot Active:</strong> Databricks warehouse is{" "}
                    <strong>{warehouseStatus.warehouse_status}</strong>. Showing persisted data from{" "}
                    {warehouseStatus.last_successful_refresh || "last successful refresh"}.
                  </span>
                </div>
                <button className="btn-secondary" onClick={() => loadAll(true)} disabled={loading}>
                  Wake & Refresh
                </button>
              </div>
            )}

            {error && (
              <div className="error-banner">
                <strong>API Connection Error:</strong> {error}
              </div>
            )}

            {loading && !summary ? (
              <LoadingSkeletonGrid count={4} />
            ) : (
              <Suspense fallback={<LoadingSkeletonGrid count={4} />}>
                <AnimatePresence mode="wait">
                  <motion.div
                    key={activePage}
                    initial={{ opacity: 0, y: 6 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -4 }}
                    transition={{ duration: 0.16 }}
                  >
                    {activePage === "overview" && (
                      <ExecutiveOverviewPage
                        summary={summary}
                        sales={sales}
                        methods={methods}
                        mlMetrics={mlMetrics}
                        mlDrift={mlDrift}
                      />
                    )}
                    {activePage === "revenue" && <RevenueAnalyticsPage />}
                    {activePage === "customers" && <CustomerAnalyticsPage />}
                    {activePage === "products" && <ProductAnalyticsPage />}
                    {activePage === "payments" && (
                      <PaymentAnalyticsPage summary={summary} methods={methods} daily={daily} />
                    )}
                    {activePage === "events" && <RealTimeEventsPage />}
                    {activePage === "churn" && (
                      <ChurnPredictionPage mlMetrics={mlMetrics} onNotify={notify} />
                    )}
                    {activePage === "fraud" && (
                      <FraudDetectionPage mlMetrics={mlMetrics} onNotify={notify} />
                    )}
                    {activePage === "recommend" && (
                      <RecommendationEnginePage mlMetrics={mlMetrics} onNotify={notify} />
                    )}
                    {activePage === "forecast" && <SalesForecastingPage mlMetrics={mlMetrics} />}
                    {activePage === "mlops" && (
                      <MlModelMonitoringPage mlModels={mlModels} mlDrift={mlDrift} />
                    )}
                    {activePage === "pipeline" && (
                      <DataPipelineMonitoringPage
                        pipelineStatus={pipelineStatus}
                        warehouseStatus={warehouseStatus}
                      />
                    )}
                    {activePage === "settings" && (
                      <SettingsPage
                        theme={theme}
                        onToggleTheme={() => setTheme((t) => (t === "dark" ? "light" : "dark"))}
                        warehouseStatus={warehouseStatus}
                        onWakeSync={() => loadAll(true)}
                      />
                    )}
                    {activePage === "docs" && <DocumentationPage />}
                  </motion.div>
                </AnimatePresence>
              </Suspense>
            )}
          </main>
        </div>

        <ToastContainer toasts={toasts} />
      </div>
    </MotionConfig>
  );
}
