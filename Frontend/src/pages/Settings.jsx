import { useEffect, useState } from "react";
import { api } from "../services/api";

const DEFAULTS = {
  daily_gaming_limit_minutes: 120,
  break_reminder_minutes: 60,
  break_reminder_enabled: true,
  notifications_enabled: true,
  high_stress_alerts: false,
  monitor_processes: true,
  monitor_games: true,
  collect_physiology: true,
  data_retention_days: 30,
};

export default function Settings() {
  const [settings, setSettings] = useState(DEFAULTS);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState(null);

  useEffect(() => { (async () => {
    try { const data = await api.settings(); setSettings({ ...DEFAULTS, ...(data || {}) }); }
    catch (e) { setMsg({ok:false, text:String(e.message||e)}); }
    finally { setLoading(false); }
  })(); }, []);

  function set(key, value) { setSettings(s => ({ ...s, [key]: value })); }

  async function save() {
    setMsg(null);
    try { await api.saveSettings(settings); setMsg({ok:true, text:"Settings saved."}); }
    catch (e) { setMsg({ok:false, text:String(e.message||e)}); }
  }

  if (loading) return <div className="muted">Loading settings...</div>;
  return (
    <div>
      <div className="page-head"><div><h1>Settings</h1><p>Configure limits, reminders, notifications, monitoring, and data retention.</p></div>
        <div className="toolbar"><button className="btn" onClick={save}>Save Settings</button></div></div>
      {msg && <div className={`notice ${msg.ok?'':'error'}`}>{msg.text}</div>}
      <div className="grid two">
        <div className="card"><h3>Gaming Limits & Breaks</h3>
          <div className="stack">
            <label>Daily gaming limit (minutes)<input className="input" type="number" min="0" value={settings.daily_gaming_limit_minutes} onChange={e=>set("daily_gaming_limit_minutes", Number(e.target.value))} /></label>
            <label>Break reminder interval (minutes)<input className="input" type="number" min="0" value={settings.break_reminder_minutes} onChange={e=>set("break_reminder_minutes", Number(e.target.value))} /></label>
            <label className="row"><input type="checkbox" checked={!!settings.break_reminder_enabled} onChange={e=>set("break_reminder_enabled", e.target.checked)} /> Enable break reminders</label>
          </div>
        </div>
        <div className="card"><h3>Notifications</h3>
          <div className="stack">
            <label className="row"><input type="checkbox" checked={!!settings.notifications_enabled} onChange={e=>set("notifications_enabled", e.target.checked)} /> Enable notifications</label>
            <label className="row"><input type="checkbox" checked={!!settings.high_stress_alerts} onChange={e=>set("high_stress_alerts", e.target.checked)} /> High estimated-stress alerts (non-medical)</label>
            <div className="muted small">Stress alerts are based on estimated indicators only.</div>
          </div>
        </div>
        <div className="card"><h3>Monitoring Preferences</h3>
          <div className="stack">
            <label className="row"><input type="checkbox" checked={!!settings.monitor_processes} onChange={e=>set("monitor_processes", e.target.checked)} /> Monitor processes/resources</label>
            <label className="row"><input type="checkbox" checked={!!settings.monitor_games} onChange={e=>set("monitor_games", e.target.checked)} /> Monitor game sessions</label>
            <label className="row"><input type="checkbox" checked={!!settings.collect_physiology} onChange={e=>set("collect_physiology", e.target.checked)} /> Collect physiological data when available</label>
          </div>
        </div>
        <div className="card"><h3>Data Retention</h3>
          <div className="stack">
            <label>Retain data for (days)<input className="input" type="number" min="1" value={settings.data_retention_days} onChange={e=>set("data_retention_days", Number(e.target.value))} /></label>
            <div className="muted small">Retention value is stored for the local system; deletion/cleanup jobs can use this setting.</div>
          </div>
        </div>
      </div>
    </div>
  );
}
