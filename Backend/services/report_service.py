"""Report generation and export service for gaming and well-being summaries."""

from __future__ import annotations

import csv
import io
import json
import time
from datetime import datetime, timezone

_generated_reports: list = []


def _now():
    return datetime.now(timezone.utc)


def _as_dt(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str):
        s = value.replace("Z", "+00:00")
        try:
            dt = datetime.fromisoformat(s)
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    return None


def _sessions_in_range(start_time=None, end_time=None):
    from .. import session_store

    start = _as_dt(start_time)
    end = _as_dt(end_time)
    sessions = session_store.list_sessions(limit=5000)
    out = []
    for s in sessions:
        st = _as_dt(s.get("start_time"))
        if st is None:
            continue
        if start and st < start:
            continue
        if end and st > end:
            continue
        out.append(s)
    return out


def generate_report(start_time=None, end_time=None) -> dict:
    """Generate a well-being report summary for the requested period."""
    from .analytics_service import get_daily_summary, get_overview
    from .stress_service import list_stress_history

    overview = get_overview()
    daily = get_daily_summary(days=7)
    sessions = _sessions_in_range(start_time, end_time)
    finished = [s for s in sessions if (s.get("session_status") or "") != "active"]
    total_seconds = sum(float(s.get("duration_seconds") or 0.0) for s in finished)
    game_names = sorted({(s.get("game_name") or "Unknown") for s in finished})
    stress = list_stress_history(limit=200)
    now = _now()
    report = {
        "report_id": f"report-{int(time.time() * 1000)}",
        "start_time": start_time or now,
        "end_time": end_time or now,
        "generated_at": now,
        "total_gaming_seconds": round(total_seconds, 2),
        "session_count": len(finished),
        "game_count": len(game_names),
        "latest_stress_score": overview.get("latest_stress_score"),
        "summary": {
            "daily": daily,
            "overview": overview,
            "games": game_names,
            "sessions": finished[:200],
            "stress_history": stress[:100],
        },
    }
    _generated_reports.insert(0, report)
    if len(_generated_reports) > 50:
        _generated_reports.pop()
    return report


def list_reports() -> list:
    """Return generated reports, newest first."""
    return list(_generated_reports)


def get_report(report_id: str) -> dict | None:
    for r in _generated_reports:
        if r.get("report_id") == report_id:
            return r
    return None


def export_report_csv(report: dict) -> bytes:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Report ID", report.get("report_id")])
    writer.writerow(["Generated At", report.get("generated_at")])
    writer.writerow(["Start", report.get("start_time")])
    writer.writerow(["End", report.get("end_time")])
    writer.writerow(["Total Gaming Seconds", report.get("total_gaming_seconds")])
    writer.writerow(["Session Count", report.get("session_count")])
    writer.writerow(["Game Count", report.get("game_count")])
    writer.writerow(["Latest Stress Score", report.get("latest_stress_score")])
    writer.writerow([])
    writer.writerow(["Sessions"])
    writer.writerow(["Game", "Start", "End", "Duration Seconds", "Status", "Detection Source", "Confidence"])
    for s in (report.get("summary") or {}).get("sessions", []):
        writer.writerow([
            s.get("game_name"), s.get("start_time"), s.get("end_time"),
            s.get("duration_seconds"), s.get("session_status"), s.get("detection_source"), s.get("confidence"),
        ])
    writer.writerow([])
    writer.writerow(["Stress History"])
    writer.writerow(["Timestamp", "Estimated Stress", "Category", "Model Version", "Confidence"])
    for r in (report.get("summary") or {}).get("stress_history", []):
        writer.writerow([r.get("timestamp"), r.get("estimated_stress"), r.get("stress_category"), r.get("model_version"), r.get("confidence")])
    return out.getvalue().encode("utf-8")


def export_report_excel(report: dict) -> bytes:
    try:
        from openpyxl import Workbook
    except ImportError as exc:
        raise RuntimeError("Excel export requires openpyxl to be installed.") from exc
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    summary_rows = [
        ["Report ID", report.get("report_id")],
        ["Generated At", str(report.get("generated_at"))],
        ["Start", str(report.get("start_time"))],
        ["End", str(report.get("end_time"))],
        ["Total Gaming Seconds", report.get("total_gaming_seconds")],
        ["Session Count", report.get("session_count")],
        ["Game Count", report.get("game_count")],
        ["Latest Stress Score", report.get("latest_stress_score")],
    ]
    for row in summary_rows:
        ws.append(row)

    ws2 = wb.create_sheet("Sessions")
    ws2.append(["Game", "Start", "End", "Duration Seconds", "Status", "Detection Source", "Confidence"])
    for s in (report.get("summary") or {}).get("sessions", []):
        ws2.append([s.get("game_name"), str(s.get("start_time")), str(s.get("end_time")), s.get("duration_seconds"), s.get("session_status"), s.get("detection_source"), s.get("confidence")])

    ws3 = wb.create_sheet("Stress")
    ws3.append(["Timestamp", "Estimated Stress", "Category", "Model Version", "Confidence"])
    for r in (report.get("summary") or {}).get("stress_history", []):
        ws3.append([str(r.get("timestamp")), r.get("estimated_stress"), r.get("stress_category"), r.get("model_version"), r.get("confidence")])

    bio = io.BytesIO()
    wb.save(bio)
    return bio.getvalue()


def export_report_pdf(report: dict) -> bytes:
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen import canvas
    except ImportError as exc:
        raise RuntimeError("PDF export requires reportlab to be installed.") from exc
    bio = io.BytesIO()
    c = canvas.Canvas(bio, pagesize=letter)
    width, height = letter
    y = height - 40
    def line(text, size=10, dy=14):
        nonlocal y
        if y < 50:
            c.showPage()
            y = height - 40
        c.setFont("Helvetica", size)
        c.drawString(40, y, str(text)[:110])
        y -= dy

    line("Digital Well-Being Report", 14, 20)
    for label, key in [
        ("Report ID", "report_id"), ("Generated At", "generated_at"), ("Start", "start_time"), ("End", "end_time"),
        ("Total Gaming Seconds", "total_gaming_seconds"), ("Session Count", "session_count"), ("Game Count", "game_count"),
        ("Latest Stress Score", "latest_stress_score"),
    ]:
        line(f"{label}: {report.get(key)}")
    line("", 10, 8)
    line("Sessions (up to 25):", 11, 16)
    for s in (report.get("summary") or {}).get("sessions", [])[:25]:
        line(f"- {s.get('game_name')} | {s.get('duration_seconds')}s | {s.get('session_status')} | {s.get('start_time')}")
    line("", 10, 8)
    line("Stress History (up to 15):", 11, 16)
    for r in (report.get("summary") or {}).get("stress_history", [])[:15]:
        line(f"- {r.get('timestamp')} | {r.get('estimated_stress')} | {r.get('stress_category')} | conf={r.get('confidence')}")
    line("", 10, 8)
    line("Note: Stress values are estimated indicators, not medical diagnosis.", 9, 14)
    c.save()
    return bio.getvalue()
