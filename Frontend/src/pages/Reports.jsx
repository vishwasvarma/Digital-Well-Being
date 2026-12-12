import { useState } from "react";
import { api } from "../services/api";
import { useApi } from "../hooks/useApi";
import { formatDateTime, formatDuration, downloadBlob } from "../services/format";

export default function Reports() {
  const { data: reports, reload } = useApi(() => api.reports(), []);
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);
  const [latest, setLatest] = useState(null);

  async function generate() {
    setBusy(true); setMsg(null);
    try {
      const payload = {};
      if (from) payload.start_time = new Date(from).toISOString();
      if (to) payload.end_time = new Date(to + "T23:59:59").toISOString();
      const report = await api.generateReport(payload);
      setLatest(report);
      setMsg({ok:true, text:`Generated ${report.report_id}`});
      await reload();
    } catch (e) { setMsg({ok:false, text:String(e.message||e)}); }
    finally { setBusy(false); }
  }

  async function exportReport(reportId, format) {
    setMsg(null);
    try {
      const base = import.meta.env.VITE_API_BASE || "";
      const res = await fetch(`${base}/api/reports/${encodeURIComponent(reportId)}/export?format=${format}`);
      if (!res.ok) throw new Error(await res.text());
      const blob = await res.blob();
      const ext = format === "excel" ? "xlsx" : format;
      downloadBlob(blob, `${reportId}.${ext}`);
    } catch (e) { setMsg({ok:false, text:String(e.message||e)}); }
  }

  const shown = latest || (reports && reports[0]) || null;
  return (
    <div>
      <div className="page-head"><div><h1>Reports</h1><p>Generate daily/weekly/monthly summaries and export PDF, CSV, or Excel.</p></div></div>
      {msg && <div className={`notice ${msg.ok?'':'error'}`}>{msg.text}</div>}
      <div className="card" style={{marginBottom:16}}>
        <div className="toolbar">
          <label className="muted">Start <input className="input" type="date" value={from} onChange={e=>setFrom(e.target.value)} /></label>
          <label className="muted">End <input className="input" type="date" value={to} onChange={e=>setTo(e.target.value)} /></label>
          <button className="btn" onClick={generate} disabled={busy}>{busy ? "Generating..." : "Generate Report"}</button>
          {shown && <>
            <button className="btn secondary" onClick={()=>exportReport(shown.report_id, "csv")}>Export CSV</button>
            <button className="btn secondary" onClick={()=>exportReport(shown.report_id, "excel")}>Export Excel</button>
            <button className="btn secondary" onClick={()=>exportReport(shown.report_id, "pdf")}>Export PDF</button>
          </>}
        </div>
        <div className="muted small" style={{marginTop:10}}>Exports include session totals and estimated stress history. Stress values are not medical diagnoses.</div>
      </div>

      <div className="grid two">
        <div className="card">
          <h3>Report Summary</h3>
          {shown ? (
            <div className="kv">
              <div className="k">Report ID</div><div>{shown.report_id}</div>
              <div className="k">Generated</div><div>{formatDateTime(shown.generated_at)}</div>
              <div className="k">Period</div><div>{formatDateTime(shown.start_time)} to {formatDateTime(shown.end_time)}</div>
              <div className="k">Total gaming</div><div>{formatDuration(shown.total_gaming_seconds)}</div>
              <div className="k">Sessions</div><div>{shown.session_count}</div>
              <div className="k">Games</div><div>{shown.game_count}</div>
              <div className="k">Latest stress score</div><div>{shown.latest_stress_score ?? "—"}</div>
            </div>
          ) : <div className="muted">No report generated yet.</div>}
        </div>
        <div className="card">
          <h3>Generated Reports</h3>
          <div className="table-wrap"><table><thead><tr><th>Report</th><th>Generated</th><th>Sessions</th><th>Total</th></tr></thead>
          <tbody>
            {(reports||[]).map(r => <tr key={r.report_id} onClick={()=>setLatest(r)} style={{cursor:"pointer"}}><td>{r.report_id}</td><td>{formatDateTime(r.generated_at)}</td><td>{r.session_count}</td><td>{formatDuration(r.total_gaming_seconds)}</td></tr>)}
            {!reports?.length && <tr><td colSpan="4" className="muted">No reports yet.</td></tr>}
          </tbody></table></div>
        </div>
      </div>
    </div>
  );
}
