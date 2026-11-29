import { Menu, Moon, RefreshCw, Sun, User, Zap } from "lucide-react";

export function Topbar({
  title,
  theme,
  onToggleTheme,
  warehouseStatus,
  lastUpdated,
  loading,
  onReload,
  onWakeSync,
  onOpenMobileMenu,
}) {
  const whState = warehouseStatus?.warehouse_status || "CHECKING";
  const isStale = warehouseStatus?.is_stale;
  const pillClass =
    whState === "QUERY_FAILED" || whState === "UNAVAILABLE"
      ? "danger"
      : isStale
      ? "stale"
      : "live";

  return (
    <header className="topbar">
      <div className="topbar-left">
        <button
          className="icon-btn mobile-menu-btn"
          onClick={onOpenMobileMenu}
          aria-label="Open navigation menu"
        >
          <Menu size={18} />
        </button>
        <div>
          <h1 className="topbar-title">{title}</h1>
          <p className="topbar-sub">
            Last Refresh:{" "}
            {warehouseStatus?.last_successful_refresh
              ? new Date(warehouseStatus.last_successful_refresh).toLocaleString()
              : lastUpdated
              ? lastUpdated.toLocaleTimeString()
              : "Syncing..."}
          </p>
        </div>
      </div>

      <div className="topbar-actions">
        <span className={`status-pill ${pillClass}`} title={`Snapshot: ${warehouseStatus?.snapshot_status || "UNKNOWN"}`}>
          <span
            style={{
              width: 7,
              height: 7,
              borderRadius: "50%",
              background: "currentColor",
              display: "inline-block",
            }}
          />
          {whState} {isStale ? "(Cached)" : ""}
        </span>

        <button
          className="icon-btn"
          onClick={onToggleTheme}
          title={theme === "dark" ? "Switch to Light Mode" : "Switch to Dark Mode"}
          aria-label="Toggle color theme"
        >
          {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
        </button>

        <button className="btn-secondary" onClick={onReload} disabled={loading}>
          <RefreshCw size={14} />
          Reload
        </button>

        <button className="btn-primary" onClick={onWakeSync} disabled={loading}>
          <Zap size={14} />
          {loading ? "Syncing..." : "Sync Warehouse"}
        </button>

        <span className="status-pill" title="Workspace Engineer">
          <User size={14} />
          Admin
        </span>
      </div>
    </header>
  );
}
