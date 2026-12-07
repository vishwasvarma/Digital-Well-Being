"""Analytics and stress-history API endpoints."""

from datetime import datetime

from fastapi import APIRouter, Query

from ..schemas import (
    DailyGamingSummary,
    OverviewResponse,
    StressRecordResponse,
    WeeklySummary,
)
from ..services.analytics_service import (
    get_daily_summary,
    get_overview,
    get_weekly_summary,
)
from ..services.stress_service import list_stress_history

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