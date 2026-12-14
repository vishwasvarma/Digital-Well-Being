"""User settings API endpoints."""

import json
from typing import Any

from fastapi import APIRouter

from ..database import SessionLocal
from ..models import UserSetting

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("", response_model=dict[str, Any])
def get_settings() -> dict[str, Any]:
    """Return all stored user settings as a key/value mapping."""
    db = SessionLocal()
    try:
        rows = db.query(UserSetting).all()
        settings: dict[str, Any] = {}
        for row in rows:
            try:
                settings[row.setting_key] = json.loads(row.setting_value)
            except (ValueError, TypeError):
                settings[row.setting_key] = row.setting_value
        return settings
    finally:
        db.close()


@router.put("", response_model=dict[str, Any])
def update_settings(settings: dict[str, Any]) -> dict[str, Any]:
    """Create or update user settings."""
    db = SessionLocal()
    try:
        for key, value in settings.items():
            existing = db.query(UserSetting).filter(UserSetting.setting_key == key).first()
            existing_value = json.dumps(value)
            if existing is None:
                db.add(UserSetting(setting_key=key, setting_value=existing_value))
            else:
                existing.setting_value = existing_value
        db.commit()
        return dict(settings)
    finally:
        db.close()