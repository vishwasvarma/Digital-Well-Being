"""Pydantic schemas for the backend REST API."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel


class ProcessRecordBase(BaseModel):
    process_id: int
    process_name: str | None = None
    parent_pid: int | None = None
    executable_name: str | None = None
    process_status: str | None = None
    executable_path: str | None = None
    creation_time: str | None = None
    running_time: str | None = None
    active_window_title: str | None = None
    window_handle: int | None = None
    cpu_usage_percent: float | None = None
    memory_usage_mb: float | None = None


class ProcessRecordCreate(ProcessRecordBase):
    timestamp: datetime | None = None


class ProcessRecordResponse(BaseModel):
    id: int
    process_id: int
    process_name: str | None = None
    parent_pid: int | None = None
    executable_name: str | None = None
    process_status: str | None = None
    executable_path: str | None = None
    creation_time: str | None = None
    running_time: str | None = None
    active_window_title: str | None = None
    window_handle: int | None = None
    cpu_usage_percent: float | None = None
    memory_usage_mb: float | None = None
    timestamp: datetime | None = None


class GameClassifyRequest(BaseModel):
    executable_name: str
    executable_path: str | None = None
    process_name: str | None = None
    process_id: int | None = None
    active_window_title: str | None = None
    cpu_usage_percent: float | None = None
    memory_usage_mb: float | None = None


class GameResponse(BaseModel):
    id: int
    game_name: str
    executable_name: str
    executable_path: str | None = None
    platform: str | None = None
    detection_source: str | None = None
    external_game_id: str | None = None
    classification_status: str
    confidence: float | None = None
    last_verified_time: datetime | None = None


class GameClassificationResponse(BaseModel):
    process_id: int | None = None
    process_name: str | None = None
    executable_name: str | None = None
    executable_path: str | None = None
    classification: str
    game_name: str | None = None
    detection_source: str | None = None
    confidence: float | None = None
    reason: str | None = None


class SessionCreate(BaseModel):
    session_key: str
    game_name: str | None = None
    primary_process_id: int | None = None
    process_ids: list[int] = []
    start_time: datetime
    end_time: datetime | None = None
    duration_seconds: float = 0.0
    session_status: str = "active"
    detection_source: str | None = None
    confidence: float | None = None
    resource_summary: dict[str, Any] | None = None


class SessionResponse(BaseModel):
    session_id: int
    game_id: int | None = None
    game_name: str | None = None
    process_id: int | None = None
    start_time: datetime | None = None
    end_time: datetime | None = None
    duration_seconds: float = 0.0
    session_status: str = "active"
    detection_source: str | None = None
    confidence: float | None = None
    resource_summary: dict[str, Any] | None = None


class PhysiologicalRecordCreate(BaseModel):
    provider: str
    metric_type: str
    metric_value: float
    unit: str | None = None
    timestamp: datetime | None = None
    source_metadata: dict[str, Any] | None = None


class PhysiologicalRecordResponse(BaseModel):
    id: int
    provider: str
    metric_type: str
    metric_value: float
    unit: str | None = None
    timestamp: datetime | None = None
    source_metadata: dict[str, Any] | None = None


class StressRecordResponse(BaseModel):
    id: int
    estimated_stress: float
    stress_category: str
    model_version: str | None = None
    confidence: float | None = None
    timestamp: datetime | None = None


class OverviewResponse(BaseModel):
    total_gaming_seconds: float = 0.0
    active_sessions: int = 0
    total_sessions: int = 0
    today_gaming_seconds: float = 0.0
    latest_stress_score: float | None = None
    latest_stress_category: str | None = None


class DailyGamingSummary(BaseModel):
    date: str
    gaming_seconds: float = 0.0
    session_count: int = 0


class WeeklySummary(BaseModel):
    period_start: str
    period_end: str
    gaming_seconds: float = 0.0
    session_count: int = 0


class ReportGenerateRequest(BaseModel):
    start_time: datetime | None = None
    end_time: datetime | None = None


class ReportResponse(BaseModel):
    report_id: str
    start_time: datetime | None = None
    end_time: datetime | None = None
    generated_at: datetime | None = None
    total_gaming_seconds: float = 0.0
    session_count: int = 0
    game_count: int = 0
    latest_stress_score: float | None = None
    summary: dict[str, Any] = {}