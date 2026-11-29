import { ChevronLeft, ChevronRight, Database } from "lucide-react";
import { NAV_GROUPS } from "./navConfig";

export function Sidebar({
  activePage,
  onSelectPage,
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onCloseMobile,
}) {
  return (
    <>
      <div
        className={`mobile-overlay ${mobileOpen ? "open" : ""}`}
        onClick={onCloseMobile}
      />
      <aside
        className={`sidebar ${mobileOpen ? "mobile-open" : ""}`}
        style={{ width: collapsed ? 72 : 258 }}
      >
        <div className="sidebar-header">
          <div className="brand-wrap">
            <div className="brand-logo">
              <Database size={18} />
            </div>
            {!collapsed && (
              <div>
                <div className="brand-title">E-COMMERCE INTELLIGENCE</div>
                <div className="brand-sub">Data Engineering & AI Platform</div>
              </div>
            )}
          </div>
          <button
            className="collapse-btn"
            onClick={onToggleCollapse}
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? <ChevronRight size={15} /> : <ChevronLeft size={15} />}
          </button>
        </div>

        <nav className="nav-sections" aria-label="Primary Navigation">
          {NAV_GROUPS.map((group) => (
            <div key={group.label}>
              {!collapsed && <div className="nav-group-label">{group.label}</div>}
              {group.items.map((item) => {
                const Icon = item.icon;
                const isActive = activePage === item.id;
                return (
                  <button
                    key={item.id}
                    className={`nav-item ${isActive ? "active" : ""}`}
                    onClick={() => {
                      onSelectPage(item.id);
                      onCloseMobile();
                    }}
                    title={collapsed ? item.label : undefined}
                  >
                    <Icon size={17} style={{ flexShrink: 0 }} />
                    {!collapsed && <span>{item.label}</span>}
                  </button>
                );
              })}
            </div>
          ))}
        </nav>
      </aside>
    </>
  );
}
