"""Health & lifestyle API endpoints (Phase 10)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from ..schemas import (
    HealthOverviewResponse,
    SleepRecordCreate,
    SleepRecordResponse,
    StepRecordCreate,
    StepRecordResponse,
    WaterRecordCreate,
    WaterRecordResponse,
)
from ..services import health_service

router = APIRouter(prefix="/api/health", tags=["health"])


def _bad_request(exc: Exception) -> HTTPException:
    return HTTPException(status_code=400, detail=str(exc))


@router.get("/overview", response_model=HealthOverviewResponse)
def get_health_overview(date: str | None = Query(None, description="YYYY-MM-DD")) -> HealthOverviewResponse:
    try:
        return HealthOverviewResponse(**health_service.health_overview(date))
    except ValueError as exc:
        raise _bad_request(exc) from exc


@router.get("/trends")
def get_health_trends(days: int = Query(7, ge=1, le=90)) -> dict:
    return health_service.health_trends(days=days)


@router.get("/sleep", response_model=list[SleepRecordResponse])
def list_sleep(
    limit: int = Query(90, ge=1, le=500),
    start_date: str | None = None,
    end_date: str | None = None,
) -> list[SleepRecordResponse]:
    try:
        rows = health_service.list_sleep_records(limit=limit, start_date=start_date, end_date=end_date)
    except ValueError as exc:
        raise _bad_request(exc) from exc
    return [SleepRecordResponse(**r) for r in rows]


@router.post("/sleep", response_model=SleepRecordResponse, status_code=201)
def create_sleep(payload: SleepRecordCreate) -> SleepRecordResponse:
    if payload.total_sleep_minutes < 0 or payload.total_sleep_minutes > 24 * 60:
        raise HTTPException(status_code=400, detail="total_sleep_minutes must be between 0 and 1440")
    try:
        row = health_service.create_sleep_record(payload.model_dump())
    except ValueError as exc:
        raise _bad_request(exc) from exc
    return SleepRecordResponse(**row)


@router.get("/steps", response_model=list[StepRecordResponse])
def list_steps(
    limit: int = Query(90, ge=1, le=500),
    start_date: str | None = None,
    end_date: str | None = None,
) -> list[StepRecordResponse]:
    try:
        rows = health_service.list_step_records(limit=limit, start_date=start_date, end_date=end_date)
    except ValueError as exc:
        raise _bad_request(exc) from exc
    return [StepRecordResponse(**r) for r in rows]


@router.post("/steps", response_model=StepRecordResponse, status_code=201)
def create_steps(payload: StepRecordCreate) -> StepRecordResponse:
    if payload.total_steps < 0:
        raise HTTPException(status_code=400, detail="total_steps must be >= 0")
    try:
        row = health_service.create_step_record(payload.model_dump())
    except ValueError as exc:
        raise _bad_request(exc) from exc
    return StepRecordResponse(**row)


@router.get("/water", response_model=list[WaterRecordResponse])
def list_water(
    limit: int = Query(90, ge=1, le=500),
    start_date: str | None = None,
    end_date: str | None = None,
) -> list[WaterRecordResponse]:
    try:
        rows = health_service.list_water_records(limit=limit, start_date=start_date, end_date=end_date)
    except ValueError as exc:
        raise _bad_request(exc) from exc
    return [WaterRecordResponse(**r) for r in rows]


@router.get("/water/today")
def get_water_today(date: str | None = Query(None, description="YYYY-MM-DD")) -> dict:
    try:
        return health_service.water_for_date(date)
    except ValueError as exc:
        raise _bad_request(exc) from exc


@router.post("/water", response_model=WaterRecordResponse, status_code=201)
def create_water(payload: WaterRecordCreate) -> WaterRecordResponse:
    if payload.water_amount_ml < 0:
        raise HTTPException(status_code=400, detail="water_amount_ml must be >= 0")
    try:
        row = health_service.create_water_record(payload.model_dump())
    except ValueError as exc:
        raise _bad_request(exc) from exc
    return WaterRecordResponse(**row)
