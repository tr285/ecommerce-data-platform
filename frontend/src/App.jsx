import { lazy, Suspense, useEffect, useState } from "react";
import { AnimatePresence, MotionConfig, motion } from "framer-motion";
import { AlertTriangle } from "lucide-react";
import "./App.css";
import { api } from "./api";
import { Sidebar } from "./components/Sidebar";
import { Topbar } from "./components/Topbar";
import { LoadingSkeletonGrid, ToastContainer } from "./components/UiPrimitives";
import { ALL_NAV_ITEMS } from "./components/navConfig";
import { DATA_SOURCES, loadDashboardData } from "./dataProvider";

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

  const [dashboardState, setDashboardState] = useState({
    source: null,
    sourceLabel: "",
    isSynthetic: false,
    totalRecords: 0,
    summary: null,
    methods: [],
    daily: [],
    sales: null,
    mlModels: null,
    mlMetrics: null,
    mlDrift: null,
    pipelineStatus: null,
    warehouseStatus: null,
    demoRecords: null,
    lastRefresh: null,
    error: "",
  });
  const [loading, setLoading] = useState(true);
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

  async function refreshState(wakeWarehouse = false) {
    setLoading(true);
    try {
      if (wakeWarehouse) {
        await api.refreshDashboard().catch(() => {});
      }
      const next = await loadDashboardData();
      setDashboardState(next);
      if (next.source === DATA_SOURCES.LIVE) {
        notify("Connected to live backend data", "success");
      } else if (next.source === DATA_SOURCES.CACHED) {
        notify("Showing last successful cached snapshot", "warning");
      } else if (next.source === DATA_SOURCES.DEMO) {
        notify("Backend offline — loaded 5,000 synthetic demo records", "warning");
      }
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    let active = true;
    loadDashboardData()
      .then((next) => {
        if (active) setDashboardState(next);
      })
      .finally(() => active && setLoading(false));
    return () => {
      active = false;
    };
  }, []);

  // Automatic recovery check when in DEMO or CACHED mode (every 30s)
  useEffect(() => {
    if (
      dashboardState.source !== DATA_SOURCES.DEMO &&
      dashboardState.source !== DATA_SOURCES.CACHED
    ) {
      return undefined;
    }
    const timer = setInterval(async () => {
      try {
        await api.health();
        const recovered = await loadDashboardData();
        if (recovered.source === DATA_SOURCES.LIVE) {
          setDashboardState(recovered);
          notify("Backend recovered — switched to LIVE DATA", "success");
        }
      } catch {
        // Still offline; remain on fallback without spamming
      }
    }, 30000);
    return () => clearInterval(timer);
  }, [dashboardState.source]);

  const currentTitle = ALL_NAV_ITEMS.find((p) => p.id === activePage)?.label || "Executive Overview";
  const {
    source,
    sourceLabel,
    isSynthetic,
    totalRecords,
    summary,
    methods,
    daily,
    sales,
    mlModels,
    mlMetrics,
    mlDrift,
    pipelineStatus,
    warehouseStatus,
    demoRecords,
    lastRefresh,
    error,
  } = dashboardState;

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
            dataSource={source}
            sourceLabel={sourceLabel}
            lastUpdated={lastRefresh}
            loading={loading}
            onReload={() => refreshState(false)}
            onWakeSync={() => refreshState(true)}
            onOpenMobileMenu={() => setMobileOpen(true)}
          />

          <main className="content-area">
            {source === DATA_SOURCES.DEMO && (
              <div className="stale-banner" data-testid="demo-warning-banner">
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <AlertTriangle size={16} />
                  <span>
                    <strong>{sourceLabel}</strong> — Backend/Databricks API is offline. Displaying{" "}
                    <strong>{totalRecords.toLocaleString()}</strong> deterministic synthetic records
                    (Synthetic: {String(isSynthetic)}).
                  </span>
                </div>
                <button className="btn-secondary" onClick={() => refreshState(true)} disabled={loading}>
                  Retry Live Connection
                </button>
              </div>
            )}

            {source === DATA_SOURCES.CACHED && (
              <div className="stale-banner" data-testid="cached-warning-banner">
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <AlertTriangle size={16} />
                  <span>
                    <strong>{sourceLabel}</strong> — Warehouse:{" "}
                    <strong>{warehouseStatus?.warehouse_status || "OFFLINE"}</strong>. Showing{" "}
                    {totalRecords.toLocaleString()} persisted records from{" "}
                    {lastRefresh ? new Date(lastRefresh).toLocaleString() : "last snapshot"}.
                  </span>
                </div>
                <button className="btn-secondary" onClick={() => refreshState(true)} disabled={loading}>
                  Wake & Refresh
                </button>
              </div>
            )}

            {source === DATA_SOURCES.ERROR && (
              <div className="error-banner" data-testid="error-banner">
                <strong>{sourceLabel}</strong> — {error || "Unable to load live, cached, or demo data."}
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
                    {activePage === "revenue" && (
                      <RevenueAnalyticsPage demoSales={demoRecords ? sales : null} />
                    )}
                    {activePage === "customers" && <CustomerAnalyticsPage />}
                    {activePage === "products" && <ProductAnalyticsPage />}
                    {activePage === "payments" && (
                      <PaymentAnalyticsPage
                        summary={summary}
                        methods={methods}
                        daily={daily}
                        demoRecords={demoRecords}
                      />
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
                        onWakeSync={() => refreshState(true)}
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
