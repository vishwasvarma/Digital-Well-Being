"""Notification persistence and rule-based alert evaluation."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_

from .. import session_store
from ..database import SessionLocal
from ..models import Notification, UserSetting
from .analytics_service import get_overview


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _to_dict(row: Notification) -> dict:
    return {
        "id": int(row.id),
        "notification_type": row.notification_type,
        "message": row.message,
        "creation_time": row.creation_time,
        "read_status": bool(row.read_status),
    }


def _get_settings() -> dict:
    db = SessionLocal()
    try:
        settings = {}
        for row in db.query(UserSetting).all():
            try:
                settings[row.setting_key] = json.loads(row.setting_value)
            except (TypeError, ValueError):
                settings[row.setting_key] = row.setting_value
        return settings
    finally:
        db.close()


def list_notifications(limit: int = 50, unread_only: bool = False) -> list[dict]:
    db = SessionLocal()
    try:
        query = db.query(Notification)
        if unread_only:
            query = query.filter(Notification.read_status == False)  # noqa: E712
        rows = query.order_by(Notification.creation_time.desc(), Notification.id.desc()).limit(limit).all()
        return [_to_dict(row) for row in rows]
    finally:
        db.close()


def create_notification(notification_type: str, message: str, dedupe_minutes: int = 60) -> dict:
    db = SessionLocal()
    try:
        since = _utcnow() - timedelta(minutes=max(0, int(dedupe_minutes)))
        existing = (
            db.query(Notification)
            .filter(
                and_(
                    Notification.notification_type == notification_type,
                    Notification.message == message,
                    Notification.creation_time >= since,
                )
            )
            .order_by(Notification.id.desc())
            .first()
        )
        if existing is not None:
            return _to_dict(existing)
        record = Notification(
            notification_type=str(notification_type),
            message=str(message),
            creation_time=_utcnow(),
            read_status=False,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        return _to_dict(record)
    finally:
        db.close()


def mark_read(notification_id: int) -> dict | None:
    db = SessionLocal()
    try:
        record = db.query(Notification).filter(Notification.id == int(notification_id)).first()
        if record is None:
            return None
        record.read_status = True
        db.commit()
        db.refresh(record)
        return _to_dict(record)
    finally:
        db.close()


def _active_session_break_alerts(settings: dict) -> list[tuple[str, str, int]]:
    if not settings.get("notifications_enabled", True) or not settings.get("break_reminder_enabled", True):
        return []
    break_minutes = int(settings.get("break_reminder_minutes") or 0)
    if break_minutes <= 0:
        return []
    now = _utcnow()
    alerts = []
    for row in session_store.list_sessions(limit=200, status="active"):
        start = row.get("start_time")
        if not start:
            continue
        try:
            started = datetime.fromisoformat(str(start))
        except ValueError:
            continue
        if started.tzinfo is None:
            started = started.replace(tzinfo=timezone.utc)
        elapsed_minutes = int((now - started).total_seconds() // 60)
        if elapsed_minutes < break_minutes:
            continue
        game = row.get("game_name") or "a game"
        alerts.append(
            (
                "break_reminder",
                f"You've been playing {game} for {elapsed_minutes} min. Consider taking a break.",
                60,
            )
        )
    return alerts


def evaluate_alerts() -> dict:
    settings = _get_settings()
    candidates: list[tuple[str, str, int]] = []

    if settings.get("notifications_enabled", True):
        limit_minutes = int(settings.get("daily_gaming_limit_minutes") or 0)
        if limit_minutes > 0:
            overview = get_overview()
            today_seconds = float(overview.get("today_gaming_seconds") or 0)
            if today_seconds >= limit_minutes * 60:
                candidates.append(
                    (
                        "gaming_limit",
                        f"Today's gaming time reached {int(today_seconds // 60)} min (limit {limit_minutes} min).",
                        1440,
                    )
                )

    if settings.get("high_stress_alerts", False):
        from .stress_service import estimate_current_stress

        estimate = estimate_current_stress()
        score = estimate.get("estimated_stress")
        threshold = float(settings.get("stress_threshold") or 70)
        if score is not None and float(score) >= threshold:
            candidates.append(
                (
                    "high_stress",
                    f"Estimated stress is {float(score):.0f} (threshold {threshold:.0f}). This is not a medical diagnosis.",
                    1440,
                )
            )

    candidates.extend(_active_session_break_alerts(settings))

    created = [
        create_notification(kind, message, dedupe_minutes=window)
        for kind, message, window in candidates
    ]
    return {"created": created, "notifications": list_notifications(limit=50)}
