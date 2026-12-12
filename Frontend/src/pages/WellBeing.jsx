import { useState } from "react";
import { api } from "../services/api";
import { useApi } from "../hooks/useApi";
import BarChart from "../charts/BarChart";
import { formatDateTime, formatDuration, stressTone } from "../services/format";

export default function WellBeing() {
  const { data: current, reload: reloadCurrent } = useApi(() => api.stressCurrent(), [], { intervalMs: 10000 });
  const { data: history, reload: reloadHistory } = useApi(() => api.stressHistory(100), [], { intervalMs: 10000 });
  const { data: model, reload: reloadModel } = useApi(() => api.modelStatus(), []);
  const { data: phys, reload: reloadPhys } = useApi(() => api.physiology(100), [], { intervalMs: 10000 });
  const { data: sessions } = useApi(() => api.sessions(200), [], { intervalMs: 10000 });
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState(null);

  async function run(action, fn) { setBusy(action); setMsg(null); try { await fn(); setMsg({ ok: true, text: "Done." }); await Promise.all([reloadCurrent(), reloadHistory(), reloadModel(), reloadPhys()]); } catch (e) { setMsg({ ok: false, text: String(e.message || e) }); } finally { setBusy(""); } }

  const breaks = computeBreaks(Array.isArray(sessions) ? sessions : []);
  const chartData = [...(history || [])].reverse().slice(-20).map((r, i) => ({ label: r.timestamp ? new Date(r.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : String(i + 1), value: Number(r.estimated_stress || 0) }));
  const physGroups = groupPhys(phys || []);

  return (
    <div>
      <div className="page-head"><div><h1>Well-Being Analytics</h1><p>Estimated stress trends, gaming patterns, break patterns, and physiological measurements (when available).</p></div>
        <div className="toolbar">
          <button className="btn" disabled={!!busy} onClick={() => run('estimate', () => api.stressEstimate())}>{busy === 'estimate' ? 'Working...' : 'Compute Estimate'}</button>
          <button className="btn secondary" disabled={!!busy} onClick={() => run('train', () => api.trainModel())}>{busy === 'train' ? 'Training...' : 'Train/Compare Models'}</button>
          <button className="btn secondary" disabled={!!busy} onClick={() => run('sync', () => api.syncPhysiology({ provider: 'mock' }))}>{busy === 'sync' ? 'Syncing...' : 'Sync Mock Physiology'}</button>
        </div></div>
      {msg && <div className={`notice ${msg.ok ? '' : 'error'}`}>{msg.text}</div>}
      <div className="grid cards">
        <div className="card"><div className="muted">Current Estimated Stress</div><div className="stat">{current?.estimated_stress ?? '-'}</div><span className={`pill ${stressTone(current?.stress_category)}`}>{current?.stress_category || 'Insufficient Data'}</span></div>
        <div className="card"><div className="muted">Confidence</div><div className="stat">{current?.confidence != null ? Number(current.confidence).toFixed(2) : '-'}</div><div className="muted">{current?.estimation_mode || '-'}</div></div>
        <div className="card"><div className="muted">Model</div><div className="stat" style={{ fontSize: 20 }}>{model?.selected_model || model?.model_version || 'No model'}</div><div className="muted">{model?.status}</div></div>
        <div className="card"><div className="muted">Breaks (recent sessions)</div><div className="stat">{breaks.count}</div><div className="muted">Avg break: {formatDuration(breaks.avgSeconds)}</div></div>
      </div>

      <div className="grid two">
        <div className="card"><h3>Estimated Stress Trend</h3>
          <BarChart data={chartData} valueKey="value" labelKey="label" max={100} valueLabel={(v) => v ? String(Math.round(v)) : ""} />
          <div className="muted small">Recent stored stress estimates (0-100 indicative scale). Not a medical diagnosis.</div>
        </div>
        <div className="card"><h3>Behavioural / Physiological Summary</h3>
          <ul className="list">
            <li><span>Behavioural data</span><span className="muted">Session duration, breaks, time/frequency patterns</span></li>
            <li><span>Physiological metrics present</span><span className="muted">{Object.keys(physGroups).join(', ') || 'None'}</span></li>
            <li><span>Latest heart rate</span><span className="muted">{physGroups.heart_rate?.[0] ? `${physGroups.heart_rate[0].metric_value} bpm` : 'Not available'}</span></li>
            <li><span>Latest HRV</span><span className="muted">{physGroups.hrv?.[0] ? `${physGroups.hrv[0].metric_value} ms` : 'Not available'}</span></li>
            <li><span>Training data label type</span><span className="muted">{model?.label_type || 'proxy_rule_based (when trained)'}</span></li>
          </ul>
          {model?.label_warning && <div className="notice small" style={{ marginTop: 12 }}>{model.label_warning}</div>}
        </div>
      </div>

      <div className="card" style={{ marginTop: 16 }}>
        <h3>Physiological Measurements</h3>
        <div className="notice small" style={{ marginBottom: 12 }}>Physiological data is shown separately from behavioural data. Vendor stress scores (if any) are not treated as clinical stress measurements.</div>
        <div className="table-wrap"><table><thead><tr><th>Time</th><th>Metric</th><th>Value</th><th>Provider</th><th>Quality</th></tr></thead>
        <tbody>{(phys || []).slice(0, 20).map(r => <tr key={r.id || `${r.timestamp}-${r.metric_type}-${r.metric_value}`}><td>{formatDateTime(r.timestamp)}</td><td>{r.metric_type}</td><td>{r.metric_value} {r.unit || ''}</td><td className="muted">{r.provider}</td><td>{r.data_quality}{r.is_clinically_validated ? '' : ' (unvalidated)'}</td></tr>)}{!(phys || []).length && <tr><td colSpan="5" className="muted">No physiological records. Use sync/import endpoints or mock sync.</td></tr>}</tbody></table></div>
      </div>
    </div>
  );
}

function groupPhys(records) {
  const out = {};
  for (const r of records) { (out[r.metric_type] ||= []).push(r); }
  return out;
}
function computeBreaks(sessions) {
  const finished = sessions.filter(s => s.start_time && s.end_time).map(s => ({ start: new Date(s.start_time).getTime(), end: new Date(s.end_time).getTime() })).filter(s => !Number.isNaN(s.start) && !Number.isNaN(s.end)).sort((a, b) => a.start - b.start);
  let count = 0, total = 0;
  for (let i = 1; i < finished.length; i++) { const gap = (finished[i].start - finished[i - 1].end) / 1000; if (gap >= 5 * 60) { count++; total += gap; } }
  return { count, avgSeconds: count ? total / count : 0 };
}
