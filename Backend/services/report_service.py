"""Report generation service for gaming and well-being summaries."""

import time
from datetime import datetime, timezone

_generated_reports: list = []


def generate_report(start_time=None, end_time=None) -> dict:
    """Generate a well-being report summary for the requested period."""
    from .analytics_service import get_daily_summary, get_overview

    overview = get_overview()
    daily = get_daily_summary(days=7)
    now = datetime.now(timezone.utc)
    report = {
        "report_id": f"report-{int(time.time() * 1000)}",
        "start_time": start_time or now,
        "end_time": end_time or now,
        "generated_at": now,
        "total_gaming_seconds": overview.get("total_gaming_seconds") or 0.0,
        "session_count": int(overview.get("total_sessions") or 0),
        "game_count": 0,
        "latest_stress_score": overview.get("latest_stress_score"),
        "summary": {
            "daily": daily,
            "overview": overview,
        },
    }
    _generated_reports.insert(0, report)
    if len(_generated_reports) > 50:
        _generated_reports.pop()
    return report


def list_reports() -> list:
    """Return generated reports, newest first."""
    return list(_generated_reports)