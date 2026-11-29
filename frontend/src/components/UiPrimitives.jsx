import { motion } from "framer-motion";

export function KpiCard({ title, value, subtitle, icon: Icon, trend, tone = "neutral" }) {
  const toneColor =
    tone === "positive"
      ? "var(--success)"
      : tone === "warning"
      ? "var(--warning)"
      : tone === "danger"
      ? "var(--danger)"
      : "var(--text)";

  return (
    <motion.div
      className="kpi-card"
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.22 }}
    >
      <div className="kpi-top">
        <span className="kpi-title">{title}</span>
        {Icon && (
          <div className="kpi-icon-box">
            <Icon size={16} />
          </div>
        )}
      </div>
      <div className="kpi-value" style={{ color: toneColor }}>
        {value}
      </div>
      {(subtitle || trend) && (
        <div className="kpi-foot">
          <span>{subtitle}</span>
          {trend && <span className="badge">{trend}</span>}
        </div>
      )}
    </motion.div>
  );
}

export function LoadingSkeletonGrid({ count = 4 }) {
  return (
    <div className="page-stack">
      <div className="kpi-grid">
        {Array.from({ length: count }).map((_, i) => (
          <div key={i} className="skeleton" style={{ height: 108 }} />
        ))}
      </div>
      <div className="chart-grid-2">
        <div className="skeleton" style={{ height: 300 }} />
        <div className="skeleton" style={{ height: 300 }} />
      </div>
    </div>
  );
}

export function ToastContainer({ toasts }) {
  if (!toasts || toasts.length === 0) return null;
  return (
    <div className="toast-stack" role="status" aria-live="polite">
      {toasts.map((t) => (
        <div key={t.id} className={`toast ${t.type || "info"}`}>
          {t.message}
        </div>
      ))}
    </div>
  );
}
