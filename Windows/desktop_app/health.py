"""Health & lifestyle tab helpers for the Windows desktop app (Phase 10)."""

from __future__ import annotations

from datetime import date

from Backend.services import health_service


def today_str() -> str:
    return date.today().isoformat()


def load_overview(target_date: str | None = None) -> dict:
    return health_service.health_overview(target_date or today_str())


def load_trends(days: int = 7) -> dict:
    return health_service.health_trends(days=days)


def load_recent() -> dict:
    return {
        "sleep": health_service.list_sleep_records(limit=10),
        "steps": health_service.list_step_records(limit=10),
        "water": health_service.list_water_records(limit=10),
    }


def save_sleep(sleep_date: str, total_sleep_minutes: int) -> dict:
    return health_service.create_sleep_record({
        "sleep_date": sleep_date,
        "total_sleep_minutes": int(total_sleep_minutes),
        "source": "manual",
    })


def save_steps(record_date: str, total_steps: int) -> dict:
    return health_service.create_step_record({
        "record_date": record_date,
        "total_steps": int(total_steps),
        "source": "manual",
    })


def save_water(record_date: str, water_amount_ml: int) -> dict:
    return health_service.create_water_record({
        "record_date": record_date,
        "water_amount_ml": int(water_amount_ml),
        "source": "manual",
    })


def fmt_sleep_minutes(value) -> str:
    if value is None:
        return "-"
    mins = max(0, int(value))
    return f"{mins // 60}h {mins % 60}m"
