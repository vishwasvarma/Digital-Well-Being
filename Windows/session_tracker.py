"""Gaming session tracking interface (Phase 4 placeholder).

This module intentionally contains no persistence yet. It defines the shape
future session records will use so the orchestrator can be wired up in Phase 4
without redesigning the rest of the system.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from itertools import count

_session_ids = count(1)


@dataclass
class GamingSession:
    session_id: int
    game_id: int | None
    game_name: str | None
    process_id: int
    start_time: datetime
    end_time: datetime | None = None
    duration_seconds: float = 0.0
    session_status: str = "active"
    resource_summary: dict = field(default_factory=dict)

    def close(self, end_time=None):
        self.end_time = end_time or datetime.now(timezone.utc)
        self.duration_seconds = max(
            0.0, (self.end_time - self.start_time).total_seconds()
        )
        self.session_status = "ended"
        return self


class SessionTracker:
    """Tracks active sessions in memory only (Phase 4 will add the database)."""

    def __init__(self):
        self._active = {}

    def start(self, game_name, process_id):
        if process_id in self._active:
            return self._active[process_id]
        session = GamingSession(
            session_id=next(_session_ids),
            game_id=None,
            game_name=game_name,
            process_id=process_id,
            start_time=datetime.now(timezone.utc),
        )
        self._active[process_id] = session
        return session

    def end(self, process_id):
        session = self._active.pop(process_id, None)
        return session.close() if session else None

    def get_active(self):
        return list(self._active.values())

    def sync(self, running_game_process_ids):
        """Close sessions whose processes are gone and return closed sessions."""
        closed = []
        for pid in list(self._active):
            if pid not in running_game_process_ids:
                closed.append(self.end(pid))
        return closed
