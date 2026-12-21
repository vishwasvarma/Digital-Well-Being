"""Background monitoring worker for the desktop app."""

from __future__ import annotations

import time
import traceback
from datetime import datetime, timezone

import requests
from PySide6.QtCore import QObject, Signal, Slot

from Backend import session_store
from Backend.services import notification_service
from Windows.api_client import BackendClient

from Windows.monitor import collect_processes
from Windows.game_classifier import classify_windows_processes
from Windows.session_tracker import SessionTracker


def _today_utc_iso():
    return datetime.now(timezone.utc).date().isoformat()


def _safe_float(value, default=0.0):
    try:
        return float(value)
    except Exception:
        return default


class MonitorWorker(QObject):
    status = Signal(str)
    snapshot = Signal(dict)
    alert = Signal(dict)
    error = Signal(str)
    finished = Signal()

    def __init__(self, settings: dict):
        super().__init__()
        self.settings = dict(settings)
        self._running = False
        self._last_limit_alert_day = None
        self._break_reminder_marks: dict[str, int] = {}

    @Slot()
    def stop(self):
        self._running = False

    def update_settings(self, settings: dict):
        self.settings.update(settings)

    def _backend_client(self):
        url = str(self.settings.get("backend_url") or "").strip()
        if not self.settings.get("sync_to_backend") or not url:
            return None
        return BackendClient(base_url=url)

    def _check_backend(self):
        url = str(self.settings.get("backend_url") or "").strip().rstrip("/")
        if not url:
            return {"connected": False, "detail": "Backend URL not set"}
        try:
            r = requests.get(f"{url}/health", timeout=2.5)
            if r.ok:
                return {"connected": True, "detail": f"Connected ({url})"}
            return {"connected": False, "detail": f"HTTP {r.status_code} ({url})"}
        except Exception as exc:
            return {"connected": False, "detail": f"Disconnected: {exc.__class__.__name__}"}

    def _check_physiology(self):
        # Local DB check (works without backend/web dashboard)
        try:
            from Backend.database import SessionLocal
            from Backend.models import PhysiologicalRecord

            db = SessionLocal()
            try:
                row = db.query(PhysiologicalRecord).order_by(PhysiologicalRecord.timestamp.desc()).first()
            finally:
                db.close()
            if row is None:
                return {"connected": False, "detail": "No physiological records found"}
            ts = row.timestamp
            age_min = None
            if ts:
                now = datetime.now(timezone.utc)
                t = ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
                age_min = int(max(0, (now - t).total_seconds()) // 60)
            age_text = f", {age_min} min ago" if age_min is not None else ""
            return {"connected": True, "detail": f"Last record: {row.metric_type}={row.metric_value}{age_text}"}
        except Exception as exc:
            return {"connected": False, "detail": f"Unavailable: {exc.__class__.__name__}"}

    def _daily_summary(self):
        sessions = session_store.list_sessions(limit=1000)
        today = _today_utc_iso()
        total = 0.0
        count = 0
        active = 0
        for s in sessions:
            status = s.get("session_status") or ""
            if status == "active":
                active += 1
                # count elapsed active time for today if started today
                start = str(s.get("start_time") or "")
                if start[:10] == today:
                    try:
                        st = datetime.fromisoformat(start)
                        if st.tzinfo is None:
                            st = st.replace(tzinfo=timezone.utc)
                        total += max(0.0, (datetime.now(timezone.utc) - st).total_seconds())
                        count += 1
                    except Exception:
                        pass
                continue
            if str(s.get("start_time") or "")[:10] == today:
                total += _safe_float(s.get("duration_seconds"))
                count += 1
        return {
            "date": today,
            "total_seconds": round(total, 2),
            "session_count": count,
            "active_sessions": active,
        }

    def _emit_alerts(self, summary, active_sessions):
        settings = self.settings
        today = summary["date"]
        limit_min = int(settings.get("daily_gaming_limit_minutes") or 0)
        if settings.get("notifications_enabled") and limit_min > 0:
            limit_sec = limit_min * 60
            if summary["total_seconds"] >= limit_sec and self._last_limit_alert_day != today:
                self._last_limit_alert_day = today
                message = f"Today's gaming time reached {int(summary['total_seconds']//60)} min (limit {limit_min} min)."
                notification_service.create_notification("gaming_limit", message, dedupe_minutes=1440)
                self.alert.emit({
                    "kind": "gaming_limit",
                    "title": "Gaming time limit reached",
                    "message": message,
                })


        if settings.get("notifications_enabled") and settings.get("break_reminder_enabled"):
            break_min = int(settings.get("break_reminder_minutes") or 0)
            if break_min > 0:
                for s in active_sessions:
                    start = s.get("start_time")
                    if not start:
                        continue
                    try:
                        st = datetime.fromisoformat(str(start))
                        if st.tzinfo is None:
                            st = st.replace(tzinfo=timezone.utc)
                        elapsed_min = int((datetime.now(timezone.utc) - st).total_seconds() // 60)
                    except Exception:
                        continue
                    if elapsed_min < break_min:
                        continue
                    key = str(s.get("session_key") or s.get("game_name") or "session")
                    due_mark = elapsed_min // break_min
                    if self._break_reminder_marks.get(key, 0) < due_mark:
                        self._break_reminder_marks[key] = due_mark
                        message = f"You've been playing {s.get('game_name', 'a game')} for {elapsed_min} min. Consider taking a break."
                        notification_service.create_notification("break_reminder", message)
                        self.alert.emit({
                            "kind": "break_reminder",
                            "title": "Break reminder",
                            "message": message,
                        })


    @Slot()
    def run(self):
        self._running = True
        self.status.emit("Monitoring started")
        tracker = SessionTracker()
        try:
            resumed = tracker.load_active_sessions()
        except Exception:
            resumed = 0
        if resumed:
            self.status.emit(f"Resumed {resumed} active session(s)")
        api_client = self._backend_client()

        try:
            while self._running:
                cycle_started = time.time()
                try:
                    processes = collect_processes(resource_interval=1.0, include_resources=True)
                    grouped = classify_windows_processes(
                        processes,
                        use_online=False,
                        use_cache=True,
                    )
                    process_by_pid = {p.get("process_id"): p for p in processes}
                    if self.settings.get("monitor_games", True):
                        event = tracker.sync(grouped.get("Game", []), process_by_pid=process_by_pid)
                    else:
                        event = {"started": [], "active": tracker.get_active(), "ended": []}

                    backend_status = self._check_backend()
                    physiology_status = self._check_physiology()

                    sync_count = 0
                    sync_error = None
                    if self.settings.get("monitor_processes", True) and self.settings.get("sync_to_backend", True):
                        client = api_client or self._backend_client()
                        if client is not None:
                            try:
                                rows = [p for p in processes if p.get("process_id")]
                                rows.sort(key=lambda p: (_safe_float(p.get("cpu_usage_percent")), _safe_float(p.get("memory_usage_mb"))), reverse=True)
                                ts = datetime.now(timezone.utc).isoformat()
                                payload = []
                                for p in rows[:80]:
                                    payload.append({
                                        "process_id": int(p.get("process_id")),
                                        "process_name": p.get("process_name"),
                                        "parent_pid": p.get("parent_pid"),
                                        "executable_name": p.get("executable_name"),
                                        "process_status": p.get("process_status"),
                                        "executable_path": p.get("executable_path"),
                                        "creation_time": p.get("creation_time"),
                                        "running_time": p.get("running_time"),
                                        "active_window_title": p.get("active_window_title"),
                                        "window_handle": p.get("window_handle"),
                                        "cpu_usage_percent": p.get("cpu_usage_percent"),
                                        "memory_usage_mb": p.get("memory_usage_mb"),
                                        "timestamp": ts,
                                    })
                                if payload:
                                    client.post_processes(payload)
                                    sync_count = len(payload)
                            except Exception as exc:
                                sync_error = str(exc)

                    summary = self._daily_summary()
                    active = tracker.get_active()
                    self._emit_alerts(summary, active)
                    self.snapshot.emit({
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "process_count": len(processes),
                        "active_sessions": active,
                        "recent_sessions": tracker.get_history(limit=10),
                        "daily_summary": summary,
                        "backend_status": backend_status,
                        "physiology_status": physiology_status,
                        "sync_count": sync_count,
                        "sync_error": sync_error,
                        "event": event,
                    })
                    self.status.emit(f"Last update: {datetime.now().strftime('%H:%M:%S')} | Processes: {len(processes)} | Active games: {len(active)}")
                except Exception:
                    self.error.emit(traceback.format_exc(limit=2))

                interval = max(2, int(self.settings.get("monitor_interval_seconds") or 10))
                elapsed = time.time() - cycle_started
                remaining = interval - elapsed
                while self._running and remaining > 0:
                    time.sleep(min(0.5, remaining))
                    remaining -= 0.5
        finally:
            try:
                ended = tracker.end_all(status="ended")
                if ended:
                    self.status.emit(f"Stopped monitoring ({len(ended)} session(s) closed)")
                else:
                    self.status.emit("Monitoring stopped")
            except Exception:
                pass
            self.finished.emit()
