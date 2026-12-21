import { useMemo, useState } from "react";
import { api } from "../services/api";
import { useApi } from "../hooks/useApi";
import BarChart from "../charts/BarChart";
import { formatDuration } from "../services/format";

function today() { return new Date().toISOString().slice(0, 10); }
function fmtSleep(mins) {
  if (mins == null || Number.isNaN(Number(mins))) return "-";
  const m = Math.max(0, Math.round(Number(mins)));
  const h = Math.floor(m / 60); const r = m % 60;
  return `${h}h ${r}m`;
}

export default function HealthLifestyle() {
  const [days, setDays] = useState(7);
  const { data: overview, reload: reloadOverview, error } = useApi(() => api.healthOverview(), [], { intervalMs: 15000 });
  const { data: trends, reload: reloadTrends } = useApi(() => api.healthTrends(days), [days], { intervalMs: 15000 });
  const { data: sleepRows, reload: reloadSleep } = useApi(() => api.sleep(30), []);
  const { data: stepRows, reload: reloadSteps } = useApi(() => api.steps(30), []);
  const { data: waterRows, reload: reloadWater } = useApi(() => api.water(30), []);
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState("");

  const [sleepDate, setSleepDate] = useState(today());
  const [sleepMins, setSleepMins] = useState(480);
  const [sleepStart, setSleepStart] = useState("");
  const [sleepWake, setSleepWake] = useState("");

  const [stepDate, setStepDate] = useState(today());
  const [steps, setSteps] = useState(5000);

  const [waterDate, setWaterDate] = useState(today());
  const [waterMl, setWaterMl] = useState(250);

  async function refreshAll() {
    await Promise.all([reloadOverview(), reloadTrends(), reloadSleep(), reloadSteps(), reloadWater()]);
  }
  async function run(name, fn) {
    setBusy(name); setMsg(null);
    try { await fn(); await refreshAll(); setMsg({ ok: true, text: "Saved." }); }
    catch (e) { setMsg({ ok: false, text: String(e.message || e) }); }
    finally { setBusy(""); }
  }

  const sleepSeries = (trends?.sleep?.series || []).map(d => ({ ...d, label: d.date }));
  const stepSeries = (trends?.steps?.series || []).map(d => ({ ...d, label: d.date }));
  const waterSeries = (trends?.water?.series || []).map(d => ({ ...d, label: d.date, water_amount_ml: d.water_amount_ml || 0 }));

  const water = overview?.water;
  const waterValue = water?.water_amount_ml != null ? `${water.water_amount_ml} ml` : "No data";
  const waterNote = water?.is_estimated ? "Estimated (based on previous recorded intake)" : (water?.source ? `Source: ${water.source}` : (water?.message || ""));

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>Health & Lifestyle</h1>
          <p>Sleep, daily steps, and water intake alongside gaming activity. Manual entry supported; smartwatch integration is optional later.</p>
        </div>
        <div className="toolbar">
          <label className="muted">Trend window
            <select className="input" value={days} onChange={e => setDays(Number(e.target.value))}>
              <option value={7}>7 days</option><option value={14}>14 days</option><option value={30}>30 days</option>
            </select>
          </label>
        </div>
      </div>

      {error && <div className="notice error">{String(error.message || error)}</div>}
      {msg && <div className={`notice ${msg.ok ? "" : "error"}`}>{msg.text}</div>}

      <div className="grid cards">
        <div className="card"><div className="muted">Sleep (Today)</div><div className="stat">{fmtSleep(overview?.sleep?.total_sleep_minutes)}</div><div className="muted">{overview?.sleep?.source ? `Source: ${overview.sleep.source}` : "No data"}</div></div>
        <div className="card"><div className="muted">Steps (Today)</div><div className="stat">{overview?.steps?.total_steps ?? "-"}</div><div className="muted">{overview?.steps?.source ? `Source: ${overview.steps.source}` : "No data"}</div></div>
        <div className="card"><div className="muted">Water Intake (Today)</div><div className="stat">{waterValue}</div><div className="muted">{water?.is_estimated ? "Estimated" : (water?.source || "Actual/none")}</div></div>
        <div className="card"><div className="muted">Gaming (Today)</div><div className="stat">{formatDuration(overview?.gaming?.today_gaming_seconds || 0)}</div><div className="muted">Active sessions: {overview?.gaming?.active_sessions ?? 0}</div></div>
      </div>

      {water?.is_estimated && <div className="notice" style={{ marginBottom: 16 }}><strong>Water Intake Today:</strong> {water.water_amount_ml} ml (Estimated). {water.message || "Based on previous recorded intake."}</div>}
      {!water?.is_estimated && water?.water_amount_ml == null && <div className="notice" style={{ marginBottom: 16 }}>No water intake data for today. Add a manual entry below.</div>}

      <div className="grid two">
        <div className="card"><h3>Sleep History</h3>
          <BarChart data={sleepSeries} valueKey="total_sleep_minutes" labelKey="label" valueLabel={(v)=>v?`${Math.round(v/60)}h`:""} />
          <div className="muted small">Average: {fmtSleep(trends?.sleep?.average_sleep_minutes)} ({trends?.sleep?.days_with_data || 0} day(s) with data)</div>
        </div>
        <div className="card"><h3>Steps History</h3>
          <BarChart data={stepSeries} valueKey="total_steps" labelKey="label" valueLabel={(v)=>v? (v>=1000?`${(v/1000).toFixed(1)}k`:String(v)):""} />
          <div className="muted small">Average: {trends?.steps?.average_daily_steps != null ? Math.round(trends.steps.average_daily_steps) : "-"} steps/day</div>
        </div>
      </div>

      <div className="grid two" style={{ marginTop: 16 }}>
        <div className="card"><h3>Water Intake History</h3>
          <BarChart data={waterSeries} valueKey="water_amount_ml" labelKey="label" valueLabel={(v)=>v?`${Math.round(v/250)}`:""} />
          <div className="muted small">Bars show recorded/estimated ml per day (label scaled). Average: {trends?.water?.average_daily_water_ml != null ? `${Math.round(trends.water.average_daily_water_ml)} ml` : "-"}.</div>
        </div>
        <div className="card"><h3>Manual Data Entry</h3>
          <div className="stack">
            <div className="row"><strong style={{minWidth:90}}>Sleep</strong><input className="input" type="date" value={sleepDate} onChange={e=>setSleepDate(e.target.value)} /><input className="input" type="number" min="0" max="1440" value={sleepMins} onChange={e=>setSleepMins(e.target.value)} placeholder="Minutes" /><button className="btn" disabled={busy==="sleep"} onClick={()=>run("sleep", ()=>api.saveSleep({ sleep_date: sleepDate, total_sleep_minutes: Number(sleepMins), sleep_start_time: sleepStart || null, wake_up_time: sleepWake || null, source: "manual" }))}>Save</button></div>
            <div className="row muted small"><span style={{minWidth:90}}></span><label>Start <input className="input" type="datetime-local" value={sleepStart} onChange={e=>setSleepStart(e.target.value)} /></label><label>Wake <input className="input" type="datetime-local" value={sleepWake} onChange={e=>setSleepWake(e.target.value)} /></label></div>
            <div className="row"><strong style={{minWidth:90}}>Steps</strong><input className="input" type="date" value={stepDate} onChange={e=>setStepDate(e.target.value)} /><input className="input" type="number" min="0" value={steps} onChange={e=>setSteps(e.target.value)} placeholder="Steps" /><button className="btn" disabled={busy==="steps"} onClick={()=>run("steps", ()=>api.saveSteps({ record_date: stepDate, total_steps: Number(steps), source: "manual" }))}>Save</button></div>
            <div className="row"><strong style={{minWidth:90}}>Water</strong><input className="input" type="date" value={waterDate} onChange={e=>setWaterDate(e.target.value)} /><input className="input" type="number" min="0" value={waterMl} onChange={e=>setWaterMl(e.target.value)} placeholder="ml" /><button className="btn" disabled={busy==="water"} onClick={()=>run("water", ()=>api.saveWater({ record_date: waterDate, water_amount_ml: Number(waterMl), source: "manual" }))}>Save</button></div>
            <div className="muted small">Water estimates are calculated only when no actual record exists for a day and are not stored as actual intake.</div>
          </div>
        </div>
      </div>

      <div className="grid two" style={{ marginTop: 16 }}>
        <div className="card"><h3>Recent Sleep Records</h3>
          <div className="table-wrap"><table><thead><tr><th>Date</th><th>Duration</th><th>Source</th></tr></thead>
          <tbody>{(sleepRows||[]).slice(0,10).map(r=><tr key={r.id}><td>{r.sleep_date}</td><td>{fmtSleep(r.total_sleep_minutes)}</td><td className="muted">{r.source}</td></tr>)}{!(sleepRows||[]).length && <tr><td colSpan="3" className="muted">No sleep records.</td></tr>}</tbody></table></div>
        </div>
        <div className="card"><h3>Recent Steps / Water Records</h3>
          <div className="table-wrap"><table><thead><tr><th>Type</th><th>Date</th><th>Value</th><th>Source</th></tr></thead>
          <tbody>
            {(stepRows||[]).slice(0,5).map(r=><tr key={`s-${r.id}`}><td>Steps</td><td>{r.record_date}</td><td>{r.total_steps}</td><td className="muted">{r.source}</td></tr>)}
            {(waterRows||[]).slice(0,5).map(r=><tr key={`w-${r.id}`}><td>Water</td><td>{r.record_date}</td><td>{r.water_amount_ml} ml{r.is_estimated?" (est)":""}</td><td className="muted">{r.source}</td></tr>)}
            {!(stepRows||[]).length && !(waterRows||[]).length && <tr><td colSpan="4" className="muted">No records.</td></tr>}
          </tbody></table></div>
        </div>
      </div>
    </div>
  );
}
