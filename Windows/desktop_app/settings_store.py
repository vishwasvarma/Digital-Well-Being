"""Local settings storage for the desktop app."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

DEFAULT_SETTINGS = {
    "daily_gaming_limit_minutes": 120,
    "break_reminder_minutes": 60,
    "break_reminder_enabled": True,
    "notifications_enabled": True,
    "high_stress_alerts": False,
    "monitor_processes": True,
    "monitor_games": True,
    "collect_physiology": True,
    "data_retention_days": 30,
    "monitor_interval_seconds": 10,
    "backend_url": "http://127.0.0.1:8000",
    "sync_to_backend": True,
}


def _settings_path() -> Path:
    base = Path.home() / ".digital_wellbeing"
    base.mkdir(parents=True, exist_ok=True)
    return base / "desktop_settings.json"


def load_settings(path: Path | None = None) -> dict:
    target = path or _settings_path()
    settings = deepcopy(DEFAULT_SETTINGS)
    if target.exists():
        try:
            data = json.loads(target.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                for key in DEFAULT_SETTINGS:
                    if key in data:
                        settings[key] = data[key]
        except Exception:
            return settings
    return settings


def save_settings(settings: dict, path: Path | None = None) -> dict:
    target = path or _settings_path()
    merged = deepcopy(DEFAULT_SETTINGS)
    for key in DEFAULT_SETTINGS:
        if key in settings:
            merged[key] = settings[key]
    target.write_text(json.dumps(merged, indent=2), encoding="utf-8")
    return merged
