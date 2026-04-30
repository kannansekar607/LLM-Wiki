import { NavLink } from "react-router-dom";
import { useEffect, useState } from "react";
import Icon from "./Icon";

const NAV_ITEMS = [
  { to: "/dashboard", label: "Dashboard", icon: "dashboard", shortcut: "G D" },
  { to: "/chat", label: "Sales Workspace", icon: "chat", shortcut: "G W" },
  { to: "/wiki", label: "Wiki", icon: "book", shortcut: "G K" },
];

export default function Sidebar() {
  const [theme, setTheme] = useState(() => {
    return document.documentElement.getAttribute("data-theme") || "light";
  });
  const [collapsed, setCollapsed] = useState(() => {
    return localStorage.getItem("sidebarCollapsed") === "true";
  });

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("theme", theme);
  }, [theme]);

  useEffect(() => {
    localStorage.setItem("sidebarCollapsed", String(collapsed));
    document.documentElement.setAttribute("data-sidebar", collapsed ? "collapsed" : "expanded");
  }, [collapsed]);

  return (
    <aside className={`sidebar ${collapsed ? "is-collapsed" : ""}`} aria-label="Primary navigation">
      <div className="sidebar-brand">
        <div className="sidebar-brand-mark" aria-hidden="true">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
            <defs>
              <linearGradient id="logoGrad" x1="0" y1="0" x2="1" y2="1">
                <stop offset="0" stopColor="currentColor" />
                <stop offset="1" stopColor="currentColor" stopOpacity="0.7" />
              </linearGradient>
            </defs>
            <path d="M12 3 L17 12 L12 21 L7 12 Z" fill="url(#logoGrad)" />
            <circle cx="12" cy="12" r="2.2" fill="#fff" />
          </svg>
        </div>
        <div className="sidebar-brand-text">
          <div className="sidebar-brand-title">Bayes Compass</div>
          <div className="sidebar-brand-sub">Sales Intelligence</div>
        </div>
        <button
          className="sidebar-collapse"
          onClick={() => setCollapsed((c) => !c)}
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          title={collapsed ? "Expand" : "Collapse"}
        >
          <Icon name="panelLeft" size={16} />
        </button>
      </div>

      <nav className="sidebar-nav">
        <div className="sidebar-section-label">Workspace</div>
        {NAV_ITEMS.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            className={({ isActive }) => `sidebar-link ${isActive ? "is-active" : ""}`}
            title={item.label}
          >
            <span className="sidebar-link-icon">
              <Icon name={item.icon} size={18} />
            </span>
            <span className="sidebar-link-text">{item.label}</span>
            <span className="sidebar-link-shortcut" aria-hidden="true">{item.shortcut}</span>
          </NavLink>
        ))}
      </nav>

      <div className="sidebar-footer">
        <button
          className="sidebar-footer-btn"
          onClick={() => setTheme((t) => (t === "dark" ? "light" : "dark"))}
          title={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
          aria-label="Toggle theme"
        >
          <span className="sidebar-link-icon">
            <Icon name={theme === "dark" ? "sun" : "moon"} size={18} />
          </span>
          <span className="sidebar-link-text">
            {theme === "dark" ? "Light mode" : "Dark mode"}
          </span>
        </button>

        <div className="sidebar-user">
          <div className="sidebar-user-avatar">SC</div>
          <div className="sidebar-user-meta">
            <div className="sidebar-user-name">Sales Console</div>
            <div className="sidebar-user-role">v0.1 · Internal</div>
          </div>
        </div>
      </div>
    </aside>
  );
}
