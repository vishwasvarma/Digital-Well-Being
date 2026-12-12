"""Analytics and stress-history API endpoints."""

from datetime import datetime

from fastapi import APIRouter, Query

from ..schemas import (
    DailyGamingSummary,
    ModelStatusResponse,
    ModelTrainingResponse,
    OverviewResponse,
    StressEstimateResponse,
    StressRecordResponse,
    WeeklySummary,
)
from ..services.analytics_service import (
    get_daily_summary,
    get_overview,
    get_weekly_summary,
)
from ..services.stress_service import (
    estimate_current_stress,
    get_model_status,
    list_stress_history,
    record_current_stress,
    train_stress_model,
)

router = APIRouter(prefix="/api/analytics", tags=["analytics"])
stress_router = APIRouter(prefix="/api/stress", tags=["stress"])


@router.get("/overview", response_model=OverviewResponse)
def get_overview_endpoint():
    """Return combined gaming and latest stress information."""
    return get_overview()


@router.get("/daily", response_model=list[DailyGamingSummary])
def get_daily_endpoint(days: int = Query(7, ge=1, le=60)) -> list[DailyGamingSummary]:
    """Return per-day gaming summaries for the requested window."""
    return get_daily_summary(days=days)


@router.get("/weekly", response_model=WeeklySummary)
def get_weekly_endpoint():
    """Return the weekly gaming summary."""
    return get_weekly_summary()


@stress_router.get("/history", response_model=list[StressRecordResponse])
def get_stress_history(
    limit: int = Query(100, ge=1, le=1000),
    since: datetime | None = None,
) -> list[StressRecordResponse]:
    """Return recent estimated stress records."""
    return list_stress_history(limit=limit, since=since)


@stress_router.get("/current", response_model=StressEstimateResponse)
def get_current_stress() -> StressEstimateResponse:
    """Return the latest stress estimate with explainability metadata."""
    return StressEstimateResponse(**estimate_current_stress())


@stress_router.post("/estimate", response_model=StressEstimateResponse)
def create_stress_estimate() -> StressEstimateResponse:
    """Compute and persist a current stress estimate when data is sufficient."""
    return StressEstimateResponse(**record_current_stress())


@stress_router.get("/model-status", response_model=ModelStatusResponse)
def get_stress_model_status() -> ModelStatusResponse:
    """Return stress model artifact/training status."""
    return ModelStatusResponse(**get_model_status())


@stress_router.post("/train", response_model=ModelTrainingResponse)
def train_stress_model_endpoint() -> ModelTrainingResponse:
    """Train/compare candidate stress models on available local data."""
    return ModelTrainingResponse(**train_stress_model())
