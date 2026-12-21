"""SQLAlchemy ORM models for the backend database tables."""

from datetime import datetime, timezone

from sqlalchemy import JSON as SQLA_JSON
from sqlalchemy import Boolean, DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


def _utcnow():
    return datetime.now(timezone.utc)


class ProcessRecord(Base):
    """One monitoring sample of a Windows process (Phase 5 table)."""

    __tablename__ = "process_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    process_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    process_name: Mapped[str | None] = mapped_column(String, nullable=True)
    executable_name: Mapped[str | None] = mapped_column(String, nullable=True)
    executable_path: Mapped[str | None] = mapped_column(String, nullable=True)
    parent_pid: Mapped[int | None] = mapped_column(Integer, nullable=True)
    process_status: Mapped[str | None] = mapped_column(String, nullable=True)
    creation_time: Mapped[str | None] = mapped_column(String, nullable=True)
    running_time: Mapped[str | None] = mapped_column(String, nullable=True)
    active_window_title: Mapped[str | None] = mapped_column(String, nullable=True)
    window_handle: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cpu_usage_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    memory_usage_mb: Mapped[float | None] = mapped_column(Float, nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utcnow
    )


class Game(Base):
    """A known or identified game stored in the central database."""

    __tablename__ = "games"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    game_name: Mapped[str] = mapped_column(String, nullable=False)
    executable_name: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    executable_path: Mapped[str | None] = mapped_column(String, nullable=True)
    platform: Mapped[str | None] = mapped_column(String, nullable=True)
    detection_source: Mapped[str | None] = mapped_column(String, nullable=True)
    external_game_id: Mapped[str | None] = mapped_column(String, nullable=True)
    classification_status: Mapped[str] = mapped_column(String, nullable=False)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_verified_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utcnow
    )


class PhysiologicalRecord(Base):
    """A physiological measurement ingested from a provider or import."""

    __tablename__ = "physiological_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    provider: Mapped[str] = mapped_column(String, nullable=False)
    device: Mapped[str | None] = mapped_column(String, nullable=True)
    metric_type: Mapped[str] = mapped_column(String, nullable=False, index=True)
    metric_value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str | None] = mapped_column(String, nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    data_quality: Mapped[str] = mapped_column(
        String, nullable=False, default="unknown"
    )
    is_clinically_validated: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    original_metric_name: Mapped[str | None] = mapped_column(String, nullable=True)
    source_metadata: Mapped[dict | None] = mapped_column(SQLA_JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utcnow
    )


class StressRecord(Base):
    """An estimated stress value derived from physiological data."""

    __tablename__ = "stress_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    estimated_stress: Mapped[float] = mapped_column(Float, nullable=False)
    stress_category: Mapped[str] = mapped_column(String, nullable=False)
    model_version: Mapped[str | None] = mapped_column(String, nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utcnow
    )


class UserSetting(Base):
    """A user preference stored in the central database."""

    __tablename__ = "user_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    setting_key: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    setting_value: Mapped[str] = mapped_column(String, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utcnow
    )


class Notification(Base):
    """A generated notification such as a break reminder."""

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    notification_type: Mapped[str] = mapped_column(String, nullable=False)
    message: Mapped[str] = mapped_column(String, nullable=False)
    creation_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    read_status: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class SleepRecord(Base):
    """A daily sleep record (manual or imported)."""

    __tablename__ = "sleep_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sleep_date: Mapped[str] = mapped_column(String, nullable=False, index=True)
    sleep_start_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    wake_up_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    total_sleep_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    source: Mapped[str] = mapped_column(String, nullable=False, default="manual")
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utcnow
    )


class StepRecord(Base):
    """A daily step count record (manual or imported)."""

    __tablename__ = "step_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    record_date: Mapped[str] = mapped_column(String, nullable=False, index=True)
    total_steps: Mapped[int] = mapped_column(Integer, nullable=False)
    source: Mapped[str] = mapped_column(String, nullable=False, default="manual")
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utcnow
    )


class WaterRecord(Base):
    """A daily water intake record (manual or imported)."""

    __tablename__ = "water_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    record_date: Mapped[str] = mapped_column(String, nullable=False, index=True)
    water_amount_ml: Mapped[int] = mapped_column(Integer, nullable=False)
    source: Mapped[str] = mapped_column(String, nullable=False, default="manual")
    is_estimated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=_utcnow
    )