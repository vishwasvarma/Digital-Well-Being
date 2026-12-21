import { useState } from "react";
import { api } from "../services/api";

import { useApi } from "../hooks/useApi";
import BarChart from "../charts/BarChart";
import { formatDuration, stressTone } from "../services/format";

export default function Overview() {
  const { data: overview, error: e1, loading: l1 } = useApi(() => api.overview(), [], { intervalMs: 10000 });
  const { data: daily } = useApi(() => api.daily(7), [], { intervalMs: 10000 });
  const { data: sessions } = useApi(() => api.sessions(50), [], { intervalMs: 10000 });
  useApi(() => api.games(), [], { intervalMs: 30000 });
  const { data: alerts, reload: reloadAlerts } = useApi(() => api.alerts(20), [], { intervalMs: 30000 });
  const [alertBusy, setAlertBusy] = useState(false);
  const sessionRows = Array.isArray(sessions) ? sessions : [];

  async function evaluateAlerts() {
    setAlertBusy(true);
    try { await api.evaluateAlerts(); await reloadAlerts(); }
    finally { setAlertBusy(false); }
  }

  const current = sessionRows.find((s) => s.session_status === "active");
  const topGames = Object.entries(sessionRows.reduce((acc, s) => {
    const k = s.game_name || "Unknown"; acc[k] = (acc[k] || 0) + (Number(s.duration_seconds) || 0); return acc;
  }, {})).sort((a, b) => b[1] - a[1]).slice(0, 5);

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>Overview</h1>
          <p>Daily and weekly gaming activity with the latest estimated stress indicator.</p>
        </div>
      </div>
      {e1 && <div className="notice error">{String(e1.message || e1)}</div>}
      <div className="grid cards">
        <div className="card"><div className="muted">Total Gaming (Today)</div><div className="stat">{formatDuration(overview?.today_gaming_seconds)}</div></div>
        <div className="card"><div className="muted">Weekly Gaming</div><div className="stat">{formatDuration((daily || []).reduce((a, d) => a + Number(d.gaming_seconds || 0), 0))}</div></div>
        <div className="card"><div className="muted">Sessions</div><div className="stat">{overview?.total_sessions ?? (l1 ? "..." : 0)}</div><div className="muted">Active: {overview?.active_sessions ?? 0}</div></div>
        <div className="card"><div className="muted">Most Played</div><div className="stat" style={{ fontSize: 22 }}>{topGames[0]?.[0] || "-"}</div></div>
        <div className="card"><div className="muted">Current Game</div><div className="stat" style={{ fontSize: 22 }}>{current?.game_name || "None"}</div></div>
        <div className="card"><div className="muted">Estimated Stress</div><div className="stat">{overview?.latest_stress_score ?? "-"}</div><span className={`pill ${stressTone(overview?.latest_stress_category)}`}>{overview?.latest_stress_category || "Insufficient Data"}</span></div>
      </div>
      <div className="grid two">
        <div className="card">
          <h3>Gaming Time (Last 7 Days)</h3>
          <BarChart data={daily || []} valueKey="gaming_seconds" labelKey="date" valueLabel={(v) => v ? `${Math.round(v / 60)}m` : ""} />
        </div>
        <div className="card">
          <h3>Most Played Games</h3>
          <ul className="list">
            {topGames.length ? topGames.map(([name, sec]) => <li key={name}><span>{name}</span><span className="muted">{formatDuration(sec)}</span></li>) : <li className="muted">No sessions yet.</li>}
          </ul>
          <div className="notice small" style={{ marginTop: 12 }}>Stress values are estimated indicators for well-being support, not medical diagnosis.</div>
        </div>
      </div>
      <div className="card" style={{ marginTop: 16 }}>
        <div className="toolbar">
          <h3>Alerts &amp; Reminders</h3>
          <button className="btn secondary" disabled={alertBusy} onClick={evaluateAlerts}>{alertBusy ? "Checking..." : "Check Alerts"}</button>
        </div>
        <ul className="list">
          {(alerts || []).map((a) => <li key={a.id}><span>{a.message}</span><span className="muted">{a.notification_type}{a.read_status ? " · read" : ""} {a.read_status ? "" : <button className="btn secondary" onClick={async () => { await api.readAlert(a.id); await reloadAlerts(); }}>Mark read</button>}</span></li>)}
          {!(alerts || []).length && <li className="muted">No alerts yet. Desktop reminders and rule checks appear here.</li>}
        </ul>
      </div>
      <div className="card" style={{ marginTop: 16 }}>
        <h3>Recent Sessions</h3>

        <div className="table-wrap"><table><thead><tr><th>Game</th><th>Status</th><th>Duration</th><th>Detection</th></tr></thead>
        <tbody>{sessionRows.slice(0, 8).map(s => <tr key={s.session_id}><td>{s.game_name || "Unknown"}</td><td><span className={`pill ${s.session_status === "active" ? "good" : ""}`}>{s.session_status}</span></td><td>{formatDuration(s.duration_seconds)}</td><td className="muted">{s.detection_source || "-"}</td></tr>)}{!sessionRows.length && <tr><td colSpan="4" className="muted">No sessions found.</td></tr>}</tbody></table></div>
      </div>
    </div>
  );
}
