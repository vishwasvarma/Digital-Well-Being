"""Analytics services for gaming durations and stress information."""

from datetime import datetime, timedelta, timezone

from .. import session_store
from ..database import SessionLocal
from ..models import StressRecord

DEFAULT_SESSION_LIMIT = 1000


def get_gaming_sessions(limit: int = DEFAULT_SESSION_LIMIT):
    return session_store.list_sessions(limit=limit)


def _latest_stress():
    db = SessionLocal()
    try:
        record = db.query(StressRecord).order_by(StressRecord.timestamp.desc()).first()
        if record is None:
            return None
        return {
            "estimated_stress": float(record.estimated_stress),
            "stress_category": record.stress_category,
        }
    finally:
        db.close()


def get_overview() -> dict:
    sessions = session_store.list_sessions(limit=DEFAULT_SESSION_LIMIT)
    finished = [s for s in sessions if (s.get("session_status") or "") != "active"]
    total_seconds = sum(float(s.get("duration_seconds") or 0.0) for s in finished)
    active_sessions = sum(1 for s in sessions if (s.get("session_status") or "") == "active")
    today = datetime.now(timezone.utc).date().isoformat()
    today_seconds = sum(
        float(s.get("duration_seconds") or 0.0)
        for s in finished
        if str(s.get("start_time") or "")[:10] == today
    )
    latest_stress = _latest_stress()
    return {
        "total_gaming_seconds": round(float(total_seconds), 2),
        "active_sessions": int(active_sessions),
        "total_sessions": len(finished),
        "today_gaming_seconds": round(float(today_seconds), 2),
        "latest_stress_score": latest_stress["estimated_stress"] if latest_stress else None,
        "latest_stress_category": latest_stress["stress_category"] if latest_stress else None,
    }


def get_daily_summary(days: int = 7) -> list:
    sessions = session_store.list_sessions(limit=DEFAULT_SESSION_LIMIT)
    buckets: dict = {}
    for s in sessions:
        if (s.get("session_status") or "") == "active":
            continue
        key = str(s.get("start_time") or "")[:10]
        if not key:
            continue
        bucket = buckets.setdefault(key, {"gaming_seconds": 0.0, "session_count": 0})
        bucket["gaming_seconds"] += float(s.get("duration_seconds") or 0.0)
        bucket["session_count"] += 1

    today = datetime.now(timezone.utc).date()
    result = []
    for offset in range(days - 1, -1, -1):
        day = (today - timedelta(days=offset)).isoformat()
        bucket = buckets.get(day, {"gaming_seconds": 0.0, "session_count": 0})
        result.append({
            "date": day,
            "gaming_seconds": round(float(bucket["gaming_seconds"]), 2),
            "session_count": int(bucket["session_count"]),
        })
    return result


def get_weekly_summary() -> dict:
    daily = get_daily_summary(days=7)
    gaming_seconds = sum(float(entry["gaming_seconds"]) for entry in daily)
    session_count = sum(int(entry["session_count"]) for entry in daily)
    period_end = datetime.now(timezone.utc).date().isoformat()
    period_start = (datetime.now(timezone.utc).date() - timedelta(days=6)).isoformat()
    return {
        "period_start": period_start,
        "period_end": period_end,
        "gaming_seconds": round(float(gaming_seconds), 2),
        "session_count": int(session_count),
    }
