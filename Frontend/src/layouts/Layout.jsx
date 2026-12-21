import { useState } from "react";
import { NavLink } from "react-router-dom";

const links = [
  ["/", "Overview"],
  ["/history", "Gaming History"],
  ["/analytics", "Game Analytics"],
  ["/resources", "Resource Monitoring"],
  ["/wellbeing", "Well-Being"],
  ["/health", "Health & Lifestyle"],
  ["/reports", "Reports"],
  ["/settings", "Settings"],
];

export default function Layout({ children }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="app">
      <aside className={`sidebar ${open ? "open" : ""}`}>
        <div className="sidebar-top">
          <div>
            <div className="brand">Digital Well-Being</div>
            <div className="brand-sub">Windows gaming monitor, analytics, and estimated stress insights.</div>
          </div>
          <button className="menu-btn" onClick={() => setOpen(v => !v)} aria-label="Toggle menu">{open ? "Close" : "Menu"}</button>
        </div>
        <nav className={`nav ${open ? "show" : ""}`}>
          {links.map(([to, label]) => (
            <NavLink key={to} to={to} end={to === "/"} className={({ isActive }) => (isActive ? "active" : "")} onClick={() => setOpen(false)}>{label}</NavLink>
          ))}
        </nav>
      </aside>
      <main className="main">{children}</main>
    </div>
  );
}
