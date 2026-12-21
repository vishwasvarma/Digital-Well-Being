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
    device: str | None = None
    data_quality: str | None = None
    is_clinically_validated: bool = False
    original_metric_name: str | None = None
    source_metadata: dict[str, Any] | None = None


class PhysiologicalRecordResponse(BaseModel):
    id: int | None = None
    provider: str
    device: str | None = None
    metric_type: str
    metric_value: float
    unit: str | None = None
    timestamp: datetime | None = None
    data_quality: str = "unknown"
    is_clinically_validated: bool = False
    original_metric_name: str | None = None
    source_metadata: dict[str, Any] | None = None


class PhysiologyProviderInfo(BaseModel):
    name: str
    device: str | None = None
    description: str = ""
    available: bool = True
    hardware_required: bool = False


class PhysiologySyncRequest(BaseModel):
    provider: str
    start_time: datetime | None = None
    end_time: datetime | None = None
    options: dict[str, Any] = {}


class PhysiologySyncResponse(BaseModel):
    provider: str
    fetched: int = 0
    stored: int = 0
    skipped: int = 0
    metrics: list[str] = []
    estimated_stress: float | None = None
    records: list[PhysiologicalRecordResponse] = []


class StressRecordResponse(BaseModel):
    id: int
    estimated_stress: float
    stress_category: str
    model_version: str | None = None
    confidence: float | None = None
    timestamp: datetime | None = None


class StressEstimateResponse(BaseModel):
    estimated_stress: float | None = None
    stress_category: str
    model_version: str | None = None
    confidence: float | None = None
    estimation_mode: str | None = None
    explanation: dict[str, Any] | None = None
    features: dict[str, Any] | None = None
    timestamp: datetime | None = None


class ModelStatusResponse(BaseModel):
    model_version: str | None = None
    artifact_present: bool = False
    status: str
    selected_model: str | None = None
    trained_at: str | None = None
    training_rows: int | None = None
    label_type: str | None = None
    label_warning: str | None = None
    message: str | None = None


class ModelTrainingResponse(BaseModel):
    status: str
    message: str | None = None
    model_version: str | None = None
    selected_model: str | None = None
    usable_windows: int | None = None
    train_samples: int | None = None
    test_samples: int | None = None
    label_type: str | None = None
    label_warning: str | None = None
    model_comparison: list[dict[str, Any]] = []
    feature_importance: dict[str, float] | None = None
    artifact_path: str | None = None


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


class SleepRecordCreate(BaseModel):
    sleep_date: str
    sleep_start_time: datetime | None = None
    wake_up_time: datetime | None = None
    total_sleep_minutes: int
    source: str = "manual"


class SleepRecordResponse(BaseModel):
    id: int
    sleep_date: str
    sleep_start_time: datetime | None = None
    wake_up_time: datetime | None = None
    total_sleep_minutes: int
    source: str = "manual"
    recorded_at: datetime | None = None


class StepRecordCreate(BaseModel):
    record_date: str
    total_steps: int
    source: str = "manual"


class StepRecordResponse(BaseModel):
    id: int
    record_date: str
    total_steps: int
    source: str = "manual"
    recorded_at: datetime | None = None


class WaterRecordCreate(BaseModel):
    record_date: str
    water_amount_ml: int
    source: str = "manual"


class WaterRecordResponse(BaseModel):
    id: int
    record_date: str
    water_amount_ml: int
    source: str = "manual"
    is_estimated: bool = False
    recorded_at: datetime | None = None


class HealthOverviewResponse(BaseModel):
    date: str
    sleep: dict[str, Any] | None = None
    steps: dict[str, Any] | None = None
    water: dict[str, Any] | None = None
    gaming: dict[str, Any] | None = None


class NotificationCreate(BaseModel):
    notification_type: str
    message: str


class NotificationResponse(BaseModel):
    id: int
    notification_type: str
    message: str
    creation_time: datetime | None = None
    read_status: bool = False


class AlertEvaluationResponse(BaseModel):
    created: list[NotificationResponse] = []
    notifications: list[NotificationResponse] = []

