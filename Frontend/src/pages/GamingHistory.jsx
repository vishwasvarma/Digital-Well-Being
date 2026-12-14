import { useMemo, useState } from "react";
import { api } from "../services/api";
import { useApi } from "../hooks/useApi";
import { formatDateTime, formatDuration } from "../services/format";

export default function GamingHistory() {
  const { data: sessions, error, loading } = useApi(() => api.sessions(500), []);
  const [q, setQ] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const filtered = useMemo(() => (sessions || []).filter(s => {
    const name = (s.game_name || "").toLowerCase();
    if (q && !name.includes(q.toLowerCase())) return false;
    const t = s.start_time ? new Date(s.start_time).getTime() : 0;
    if (from && t < new Date(from).getTime()) return false;
    if (to && t > new Date(to + "T23:59:59").getTime()) return false;
    return true;
  }), [sessions, q, from, to]);

  return (
    <div>
      <div className="page-head">
        <div><h1>Gaming History</h1><p>Session history with game, start/end time, duration, and filters.</p></div>
      </div>
      <div className="card" style={{marginBottom:16}}>
        <div className="toolbar">
          <input className="input" placeholder="Filter by game name" value={q} onChange={e=>setQ(e.target.value)} />
          <label className="muted">From <input className="input" type="date" value={from} onChange={e=>setFrom(e.target.value)} /></label>
          <label className="muted">To <input className="input" type="date" value={to} onChange={e=>setTo(e.target.value)} /></label>
          <span className="muted">{filtered.length} session(s)</span>
        </div>
      </div>
      <div className="card">
        {error && <div className="notice error">{String(error.message || error)}</div>}
        <div className="table-wrap"><table>
          <thead><tr><th>Game</th><th>Start</th><th>End</th><th>Duration</th><th>Status</th><th>Detection</th></tr></thead>
          <tbody>
            {loading && <tr><td colSpan="6" className="muted">Loading...</td></tr>}
            {!loading && filtered.map(s => (
              <tr key={s.session_id}>
                <td>{s.game_name || "Unknown"}</td>
                <td>{formatDateTime(s.start_time)}</td>
                <td>{formatDateTime(s.end_time)}</td>
                <td>{formatDuration(s.duration_seconds)}</td>
                <td>{s.session_status}</td>
                <td className="muted">{s.detection_source || "—"}{s.confidence!=null?` (${s.confidence})`:""}</td>
              </tr>
            ))}
            {!loading && !filtered.length && <tr><td colSpan="6" className="muted">No sessions match the filters.</td></tr>}
          </tbody>
        </table></div>
      </div>
    </div>
  );
}
