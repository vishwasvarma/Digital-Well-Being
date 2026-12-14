"""Reliable gaming session tracking (Phase 4).

Tracks active game sessions in memory and persists them to SQLite. Sessions are
keyed by game identity (game name) so multiple processes for the same game
share one session. Launcher processes are never tracked (classifier filters
them), and only records classified as Game create sessions.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

from Backend import session_store


def _now_utc():
    return datetime.now(timezone.utc)


def _now_iso():
    return _now_utc().isoformat()


def _iso_to_dt(value):
    if not value:
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        dt = datetime.fromisoformat(str(value))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _session_key(game_result):
    name = (game_result.get("game_name") or game_result.get("process_name") or "").strip().lower()
    source = (game_result.get("detection_source") or "").strip().lower()
    return f"game:{name}|{source}" if name else None


@dataclass
class ActiveSession:
    session_key: str
    game_name: str
    primary_process_id: int
    process_ids: set[int] = field(default_factory=set)
    start_time: str = field(default_factory=_now_iso)
    detection_source: str | None = None
    confidence: float = 0.0
    session_status: str = "active"
    db_id: int | None = None
    # resource summary accumulators
    sample_count: int = 0
    cpu_total: float = 0.0
    cpu_max: float = 0.0
    mem_total: float = 0.0
    mem_max: float = 0.0
    last_seen: str = field(default_factory=_now_iso)

    def observe(self, process_rows):
        """Update resource summary from current process rows for this game."""
        self.last_seen = _now_iso()
        for row in process_rows:
            pid = row.get("process_id")
            if pid is not None:
                self.process_ids.add(int(pid))
            cpu = row.get("cpu_usage_percent")
            mem = row.get("memory_usage_mb")
            if cpu is not None:
                cpu = float(cpu)
                self.cpu_total += cpu
                if cpu > self.cpu_max:
                    self.cpu_max = cpu
            else:
                cpu = 0.0
            if mem is not None:
                mem = float(mem)
                self.mem_total += mem
                if mem > self.mem_max:
                    self.mem_max = mem
            else:
                mem = 0.0
            # count one sample per observed process row
            self.sample_count += 1

    def resource_summary(self):
        count = self.sample_count or 1
        # averages are per-sample (per process observation)
        return {
            "sample_count": self.sample_count,
            "process_count_max": len(self.process_ids),
            "avg_cpu_usage_percent": round(self.cpu_total / count, 2),
            "max_cpu_usage_percent": round(self.cpu_max, 2),
            "avg_memory_usage_mb": round(self.mem_total / count, 2),
            "max_memory_usage_mb": round(self.mem_max, 2),
        }

    def to_record(self):
        end_time = None
        duration = 0.0
        if self.session_status != "active":
            end_time = self.last_seen
            start = _iso_to_dt(self.start_time)
            end = _iso_to_dt(end_time)
            if start and end:
                duration = max(0.0, (end - start).total_seconds())
        return {
            "id": self.db_id,
            "session_key": self.session_key,
            "game_name": self.game_name,
            "primary_process_id": self.primary_process_id,
            "process_ids": sorted(self.process_ids),
            "start_time": self.start_time,
            "end_time": end_time,
            "duration_seconds": round(duration, 2),
            "session_status": self.session_status,
            "detection_source": self.detection_source,
            "confidence": round(float(self.confidence or 0.0), 2),
            "resource_summary": self.resource_summary(),
        }


class SessionTracker:
    """Tracks active gaming sessions and persists them to SQLite."""

    def __init__(self, db_path=None):
        self.db_path = session_store.init_db(db_path)
        self._active: dict[str, ActiveSession] = {}
        self._resumed_keys: set[str] = set()

    def close_stale_active_sessions(self):
        """Mark sessions left active by a previous crash/shutdown as interrupted.

        Prefer load_active_sessions() + sync() so still-running games are resumed.
        """
        return session_store.close_open_sessions(status="interrupted", db_path=self.db_path)

    def load_active_sessions(self):
        """Load active DB sessions into memory so they can be resumed or closed."""
        for row in session_store.list_sessions(limit=500, status="active", db_path=self.db_path):
            key = row.get("session_key")
            if not key or key in self._active:
                continue
            pids = row.get("process_ids") or []
            try:
                pids_set = {int(x) for x in pids}
            except Exception:
                pids_set = set()
            session = ActiveSession(
                session_key=key,
                game_name=row.get("game_name") or "Unknown Game",
                primary_process_id=int(row.get("primary_process_id") or 0),
                process_ids=pids_set,
                start_time=row.get("start_time") or _now_iso(),
                detection_source=row.get("detection_source"),
                confidence=float(row.get("confidence") or 0.0),
                session_status="active",
                db_id=row.get("id"),
            )
            # preserve existing summary totals not stored separately; keep simple
            self._active[key] = session
            self._resumed_keys.add(key)
        return len(self._resumed_keys)

    def _persist_new(self, session: ActiveSession):
        record = session.to_record()
        session.db_id = session_store.create_session(record, db_path=self.db_path)
        return session

    def _persist_update(self, session: ActiveSession, *, close=False, status=None):
        if status:
            session.session_status = status
        if close:
            session.last_seen = _now_iso()
        record = session.to_record()
        if session.db_id is None:
            session.db_id = session_store.create_session(record, db_path=self.db_path)
        else:
            session_store.update_session(session.db_id, record, db_path=self.db_path)
        return record

    def sync(self, game_results, process_by_pid=None):
        """Sync tracker with the current set of detected game process results.

        Args:
            game_results: iterable of classifier results with classification == Game.
            process_by_pid: optional dict pid -> process record (for resource data).

        Returns:
            dict with 'started', 'active', 'ended' session records.
        """
        process_by_pid = process_by_pid or {}
        now_seen_keys: dict[str, list[dict]] = {}

        for result in game_results:
            if result.get("classification") != "Game":
                continue
            key = _session_key(result)
            pid = result.get("process_id")
            if not key or pid is None:
                continue
            row = dict(process_by_pid.get(pid) or {})
            # ensure classification/resource fields present
            row.setdefault("process_id", pid)
            row.setdefault("cpu_usage_percent", result.get("cpu_usage_percent"))
            row.setdefault("memory_usage_mb", result.get("memory_usage_mb"))
            now_seen_keys.setdefault(key, []).append({"result": result, "row": row})

        started = []
        ended = []

        # Start or update sessions for games currently running
        for key, items in now_seen_keys.items():
            first = items[0]["result"]
            pids_rows = [it["row"] for it in items]
            pid_values = [int(it["result"]["process_id"]) for it in items]
            if key not in self._active:
                session = ActiveSession(
                    session_key=key,
                    game_name=first.get("game_name") or first.get("process_name") or "Unknown Game",
                    primary_process_id=pid_values[0],
                    process_ids=set(pid_values),
                    detection_source=first.get("detection_source"),
                    confidence=float(first.get("confidence") or 0.0),
                )
                session.observe(pids_rows)
                self._persist_new(session)
                self._active[key] = session
                started.append(session.to_record())
            else:
                session = self._active[key]
                # keep latest confidence/source/name if better info arrives
                if first.get("game_name"):
                    session.game_name = first["game_name"]
                session.detection_source = session.detection_source or first.get("detection_source")
                session.confidence = max(float(session.confidence or 0.0), float(first.get("confidence") or 0.0))
                # add any new PIDs
                for pid in pid_values:
                    session.process_ids.add(pid)
                session.observe(pids_rows)
                self._persist_update(session)

        # End sessions whose games are no longer present
        for key in list(self._active.keys()):
            if key in now_seen_keys:
                continue
            session = self._active.pop(key)
            # Process disappeared from detection: normal close or crash; mark ended.
            self._resumed_keys.discard(key)
            record = self._persist_update(session, close=True, status="ended")
            ended.append(record)

        active = [s.to_record() for s in self._active.values()]
        return {"started": started, "active": active, "ended": ended}

    def end_all(self, status="ended"):
        """Close all active sessions (graceful shutdown)."""
        ended = []
        for key in list(self._active.keys()):
            session = self._active.pop(key)
            ended.append(self._persist_update(session, close=True, status=status))
        return ended

    def get_active(self):
        return [s.to_record() for s in self._active.values()]

    def get_history(self, limit=50):
        return session_store.list_sessions(limit=limit, db_path=self.db_path)
