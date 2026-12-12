import { api } from "../services/api";
import { useApi } from "../hooks/useApi";
import { formatDateTime } from "../services/format";

export default function ResourceMonitoring() {
  const { data: processes, error, loading, reload } = useApi(() => api.processes(200), [], { intervalMs: 10000 });
  const byCpu = [...(processes||[])].sort((a,b)=>Number(b.cpu_usage_percent||0)-Number(a.cpu_usage_percent||0)).slice(0,10);
  const byMem = [...(processes||[])].sort((a,b)=>Number(b.memory_usage_mb||0)-Number(a.memory_usage_mb||0)).slice(0,10);
  return (
    <div>
      <div className="page-head"><div><h1>Resource Monitoring</h1><p>Recent process samples: CPU, memory, and top consumers. Auto-refreshes every 10 seconds.</p></div>
        <div className="toolbar"><button className="btn secondary" onClick={() => reload()}>Refresh</button></div></div>
      {error && <div className="notice error">{String(error.message||error)}</div>}
      <div className="grid two">
        <div className="card"><h3>Top CPU-Consuming Applications</h3>
          <div className="table-wrap"><table><thead><tr><th>Process</th><th>PID</th><th>CPU %</th><th>Memory (MB)</th></tr></thead>
          <tbody>{byCpu.map(p=><tr key={`${p.id}-${p.process_id}-cpu`}><td>{p.process_name||p.executable_name||"Unknown"}</td><td>{p.process_id}</td><td>{Number(p.cpu_usage_percent||0).toFixed(1)}</td><td>{Number(p.memory_usage_mb||0).toFixed(1)}</td></tr>)}{!byCpu.length && <tr><td colSpan="4" className="muted">No process samples.</td></tr>}</tbody></table></div>
        </div>
        <div className="card"><h3>Top Memory-Consuming Applications</h3>
          <div className="table-wrap"><table><thead><tr><th>Process</th><th>PID</th><th>Memory (MB)</th><th>CPU %</th></tr></thead>
          <tbody>{byMem.map(p=><tr key={`${p.id}-${p.process_id}-mem`}><td>{p.process_name||p.executable_name||"Unknown"}</td><td>{p.process_id}</td><td>{Number(p.memory_usage_mb||0).toFixed(1)}</td><td>{Number(p.cpu_usage_percent||0).toFixed(1)}</td></tr>)}{!byMem.length && <tr><td colSpan="4" className="muted">No process samples.</td></tr>}</tbody></table></div>
        </div>
      </div>
      <div className="card" style={{marginTop:16}}>
        <h3>Recent Process Samples</h3>
        {loading && <div className="muted">Loading...</div>}
        <div className="table-wrap"><table><thead><tr><th>Time</th><th>Process</th><th>PID</th><th>CPU %</th><th>Memory (MB)</th><th>Window</th></tr></thead>
        <tbody>{(processes||[]).slice(0,50).map(p=> <tr key={p.id}><td>{formatDateTime(p.timestamp)}</td><td>{p.process_name||p.executable_name||"Unknown"}</td><td>{p.process_id}</td><td>{Number(p.cpu_usage_percent||0).toFixed(1)}</td><td>{Number(p.memory_usage_mb||0).toFixed(1)}</td><td className="muted">{p.active_window_title||"—"}</td></tr>)}{!processes?.length && !loading && <tr><td colSpan="6" className="muted">No process data yet. Keep backend running and start the monitor with backend sync: <code>python -m Windows.main --loop --interval 10 --api http://127.0.0.1:8000</code></td></tr>}</tbody></table></div>
      </div>
    </div>
  );
}
