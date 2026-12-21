"""Health & lifestyle service: sleep, steps, water intake (Phase 10).

Water estimation rule (per spec):
- if actual data exists for the requested day, return it
- else average previous actual (non-estimated) records
- mark result as estimated; do NOT persist the estimate as an actual record
- if no historical data exists, return no-data state
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func

from ..database import SessionLocal
from ..models import SleepRecord, StepRecord, WaterRecord
from .analytics_service import get_overview as get_gaming_overview


def _today_str() -> str:
    return date.today().isoformat()


def _normalize_date(value: str | None) -> str:
    if not value:
        return _today_str()
    # accept YYYY-MM-DD; raise ValueError for bad input
    return date.fromisoformat(value[:10]).isoformat()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ---- Sleep ----

def create_sleep_record(payload: dict) -> dict:
    db = SessionLocal()
    try:
        record = SleepRecord(
            sleep_date=_normalize_date(payload.get("sleep_date")),
            sleep_start_time=payload.get("sleep_start_time"),
            wake_up_time=payload.get("wake_up_time"),
            total_sleep_minutes=int(payload["total_sleep_minutes"]),
            source=(payload.get("source") or "manual"),
            recorded_at=_utcnow(),
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return _sleep_to_dict(record)
    finally:
        db.close()


def list_sleep_records(limit: int = 90, start_date: str | None = None, end_date: str | None = None) -> list[dict]:
    db = SessionLocal()
    try:
        q = db.query(SleepRecord).order_by(SleepRecord.sleep_date.desc(), SleepRecord.id.desc())
        if start_date:
            q = q.filter(SleepRecord.sleep_date >= _normalize_date(start_date))
        if end_date:
            q = q.filter(SleepRecord.sleep_date <= _normalize_date(end_date))
        rows = q.limit(limit).all()
        return [_sleep_to_dict(r) for r in rows]
    finally:
        db.close()


def sleep_summary(days: int = 7) -> dict:
    end = date.today()
    start = end - timedelta(days=days - 1)
    records = list_sleep_records(limit=500, start_date=start.isoformat(), end_date=end.isoformat())
    # aggregate by day (latest/total for day -> sum minutes if multiple, but usually 1)
    by_day: dict[str, int] = {}
    for r in records:
        by_day[r["sleep_date"]] = by_day.get(r["sleep_date"], 0) + int(r["total_sleep_minutes"])
    series = []
    for i in range(days - 1, -1, -1):
        d = (end - timedelta(days=i)).isoformat()
        series.append({"date": d, "total_sleep_minutes": by_day.get(d, 0), "has_data": d in by_day})
    values = [v for v in by_day.values()]
    avg = round(sum(values) / len(values), 1) if values else None
    latest = records[0] if records else None
    return {"average_sleep_minutes": avg, "days_with_data": len(values), "latest": latest, "series": series}


def _sleep_to_dict(r: SleepRecord) -> dict:
    return {
        "id": r.id,
        "sleep_date": r.sleep_date,
        "sleep_start_time": r.sleep_start_time,
        "wake_up_time": r.wake_up_time,
        "total_sleep_minutes": int(r.total_sleep_minutes),
        "source": r.source,
        "recorded_at": r.recorded_at,
    }


# ---- Steps ----

def create_step_record(payload: dict) -> dict:
    db = SessionLocal()
    try:
        record = StepRecord(
            record_date=_normalize_date(payload.get("record_date")),
            total_steps=int(payload["total_steps"]),
            source=(payload.get("source") or "manual"),
            recorded_at=_utcnow(),
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return _step_to_dict(record)
    finally:
        db.close()


def list_step_records(limit: int = 90, start_date: str | None = None, end_date: str | None = None) -> list[dict]:
    db = SessionLocal()
    try:
        q = db.query(StepRecord).order_by(StepRecord.record_date.desc(), StepRecord.id.desc())
        if start_date:
            q = q.filter(StepRecord.record_date >= _normalize_date(start_date))
        if end_date:
            q = q.filter(StepRecord.record_date <= _normalize_date(end_date))
        rows = q.limit(limit).all()
        return [_step_to_dict(r) for r in rows]
    finally:
        db.close()


def steps_summary(days: int = 7) -> dict:
    end = date.today()
    start = end - timedelta(days=days - 1)
    records = list_step_records(limit=500, start_date=start.isoformat(), end_date=end.isoformat())
    by_day: dict[str, int] = {}
    for r in records:
        by_day[r["record_date"]] = by_day.get(r["record_date"], 0) + int(r["total_steps"])
    series = []
    for i in range(days - 1, -1, -1):
        d = (end - timedelta(days=i)).isoformat()
        series.append({"date": d, "total_steps": by_day.get(d, 0), "has_data": d in by_day})
    values = [v for v in by_day.values()]
    avg = round(sum(values) / len(values), 1) if values else None
    today = end.isoformat()
    return {"average_daily_steps": avg, "days_with_data": len(values), "today_steps": by_day.get(today), "series": series}


def _step_to_dict(r: StepRecord) -> dict:
    return {
        "id": r.id,
        "record_date": r.record_date,
        "total_steps": int(r.total_steps),
        "source": r.source,
        "recorded_at": r.recorded_at,
    }


# ---- Water ----

def create_water_record(payload: dict) -> dict:
    db = SessionLocal()
    try:
        record = WaterRecord(
            record_date=_normalize_date(payload.get("record_date")),
            water_amount_ml=int(payload["water_amount_ml"]),
            source=(payload.get("source") or "manual"),
            is_estimated=False,
            recorded_at=_utcnow(),
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return _water_to_dict(record)
    finally:
        db.close()


def list_water_records(limit: int = 90, start_date: str | None = None, end_date: str | None = None) -> list[dict]:
    db = SessionLocal()
    try:
        q = db.query(WaterRecord).order_by(WaterRecord.record_date.desc(), WaterRecord.id.desc())
        if start_date:
            q = q.filter(WaterRecord.record_date >= _normalize_date(start_date))
        if end_date:
            q = q.filter(WaterRecord.record_date <= _normalize_date(end_date))
        rows = q.limit(limit).all()
        return [_water_to_dict(r) for r in rows]
    finally:
        db.close()


def water_for_date(record_date: str | None = None) -> dict:
    """Return actual water for date, or an estimated average. Never persists estimates."""
    target = _normalize_date(record_date)
    db = SessionLocal()
    try:
        actual_rows = (
            db.query(WaterRecord)
            .filter(WaterRecord.record_date == target, WaterRecord.is_estimated == False)  # noqa: E712
            .order_by(WaterRecord.id.desc())
            .all()
        )
        if actual_rows:
            total = sum(int(r.water_amount_ml) for r in actual_rows)
            latest = actual_rows[0]
            return {
                "record_date": target,
                "water_amount_ml": total,
                "is_estimated": False,
                "source": latest.source,
                "recorded_at": latest.recorded_at,
                "entries": len(actual_rows),
                "message": None,
            }

        # Estimate from previous actual (non-estimated) records, grouped by day
        day_totals = (
            db.query(WaterRecord.record_date, func.sum(WaterRecord.water_amount_ml))
            .filter(WaterRecord.is_estimated == False, WaterRecord.record_date < target)  # noqa: E712
            .group_by(WaterRecord.record_date)
            .order_by(WaterRecord.record_date.desc())
            .limit(30)
            .all()
        )
        if day_totals:
            values = [int(total) for _, total in day_totals]
            avg = int(round(sum(values) / len(values)))
            return {
                "record_date": target,
                "water_amount_ml": avg,
                "is_estimated": True,
                "source": "estimated",
                "recorded_at": None,
                "entries": 0,
                "based_on_days": len(values),
                "message": "Based on previous recorded intake",
            }

        return {
            "record_date": target,
            "water_amount_ml": None,
            "is_estimated": False,
            "source": None,
            "recorded_at": None,
            "entries": 0,
            "message": "No data available",
        }
    finally:
        db.close()


def water_summary(days: int = 7) -> dict:
    end = date.today()
    start = end - timedelta(days=days - 1)
    records = list_water_records(limit=500, start_date=start.isoformat(), end_date=end.isoformat())
    by_day: dict[str, int] = {}
    for r in records:
        if r["is_estimated"]:
            continue
        by_day[r["record_date"]] = by_day.get(r["record_date"], 0) + int(r["water_amount_ml"])
    series = []
    for i in range(days - 1, -1, -1):
        d = (end - timedelta(days=i)).isoformat()
        if d in by_day:
            series.append({"date": d, "water_amount_ml": by_day[d], "is_estimated": False, "has_data": True})
        else:
            est = water_for_date(d)
            series.append({
                "date": d,
                "water_amount_ml": est["water_amount_ml"],
                "is_estimated": bool(est["is_estimated"]),
                "has_data": est["water_amount_ml"] is not None,
            })
    values = [v for v in by_day.values()]
    avg = round(sum(values) / len(values), 1) if values else None
    return {"average_daily_water_ml": avg, "days_with_data": len(values), "today": water_for_date(end.isoformat()), "series": series}


def _water_to_dict(r: WaterRecord) -> dict:
    return {
        "id": r.id,
        "record_date": r.record_date,
        "water_amount_ml": int(r.water_amount_ml),
        "source": r.source,
        "is_estimated": bool(r.is_estimated),
        "recorded_at": r.recorded_at,
    }


# ---- Overview / trends ----

def health_overview(target_date: str | None = None) -> dict:
    d = _normalize_date(target_date)
    # sleep: latest for date
    sleeps = list_sleep_records(limit=10, start_date=d, end_date=d)
    sleep = sleeps[0] if sleeps else None
    # steps: sum for date
    steps_rows = list_step_records(limit=20, start_date=d, end_date=d)
    steps_total = sum(int(r["total_steps"]) for r in steps_rows) if steps_rows else None
    steps = {"record_date": d, "total_steps": steps_total, "source": (steps_rows[0]["source"] if steps_rows else None)} if steps_rows else None
    water = water_for_date(d)
    gaming = get_gaming_overview()
    return {
        "date": d,
        "sleep": sleep,
        "steps": steps,
        "water": water,
        "gaming": {
            "today_gaming_seconds": gaming.get("today_gaming_seconds", 0),
            "active_sessions": gaming.get("active_sessions", 0),
        },
    }


def health_trends(days: int = 7) -> dict:
    return {
        "days": days,
        "sleep": sleep_summary(days=days),
        "steps": steps_summary(days=days),
        "water": water_summary(days=days),
    }
