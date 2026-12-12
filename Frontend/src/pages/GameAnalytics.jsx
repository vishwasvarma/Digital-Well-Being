import { api } from "../services/api";
import { useApi } from "../hooks/useApi";
import BarChart from "../charts/BarChart";
import { formatDuration } from "../services/format";

export default function GameAnalytics() {
  const { data: sessions, error, loading } = useApi(() => api.sessions(1000), [], { intervalMs: 10000 });
  const { data: daily } = useApi(() => api.daily(14), [], { intervalMs: 10000 });
  const rows = Array.isArray(sessions) ? sessions : [];
  const byGame = Object.values(rows.reduce((acc, s) => {
    const name = s.game_name || "Unknown";
    const item = acc[name] || { name, total: 0, count: 0, longest: 0 };
    const dur = Number(s.duration_seconds || 0);
    item.total += dur; item.count += 1; item.longest = Math.max(item.longest, dur); acc[name] = item; return acc;
  }, {})).sort((a,b)=>b.total-a.total);
  const longest = [...rows].sort((a,b)=>Number(b.duration_seconds||0)-Number(a.duration_seconds||0)).slice(0,8);
  const freqByDay = (Array.isArray(daily) ? daily : []).map(d => ({ ...d, label: d.date }));

  return (
    <div>
      <div className="page-head"><div><h1>Game Analytics</h1><p>Most-played games, daily/weekly trends, frequency, and longest sessions.</p></div></div>
      {error && <div className="notice error">{String(error.message || error)}</div>}
      {loading && !rows.length && <div className="notice">Loading session data...</div>}
      <div className="grid two">
        <div className="card"><h3>Daily Gaming Trend (14 days)</h3><BarChart data={daily||[]} valueKey="gaming_seconds" labelKey="date" valueLabel={(v)=>v?`${Math.round(v/60)}m`:""} /></div>
        <div className="card"><h3>Session Frequency (14 days)</h3><BarChart data={freqByDay} valueKey="session_count" labelKey="date" valueLabel={(v)=>v?String(v):""} /></div>
      </div>
      <div className="grid two" style={{marginTop:16}}>
        <div className="card"><h3>Most Played Games</h3>
          <div className="table-wrap"><table><thead><tr><th>Game</th><th>Total Time</th><th>Sessions</th><th>Longest</th></tr></thead>
          <tbody>{byGame.map(g => <tr key={g.name}><td>{g.name}</td><td>{formatDuration(g.total)}</td><td>{g.count}</td><td>{formatDuration(g.longest)}</td></tr>)}{!byGame.length && <tr><td colSpan="4" className="muted">No game data found. Start the monitor to record sessions.</td></tr>}</tbody></table></div>
        </div>
        <div className="card"><h3>Longest Sessions</h3>
          <ul className="list">{longest.map(s => <li key={s.session_id}><span>{s.game_name || "Unknown"}<div className="muted small">{s.session_status}</div></span><span className="muted">{formatDuration(s.duration_seconds)}</span></li>)}{!longest.length && <li className="muted">No sessions found. Start monitor/game sessions to populate this.</li>}</ul>
        </div>
      </div>
    </div>
  );
}
