"""Physiological data ingestion, provider and retrieval API endpoints."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query, status

from ..integrations.physiology.records import PhysiologicalRecord
from ..integrations.physiology.registry import create_provider, describe_providers
from ..schemas import (
    PhysiologicalRecordCreate,
    PhysiologicalRecordResponse,
    PhysiologyProviderInfo,
    PhysiologySyncRequest,
    PhysiologySyncResponse,
)
from ..services.physiology_service import (
    derive_stress,
    list_records,
    persist_records,
    sync_from_provider,
)

router = APIRouter(prefix="/api/physiology", tags=["physiology"])


def _to_response(record: dict) -> PhysiologicalRecordResponse:
    return PhysiologicalRecordResponse(
        id=record.get("id"),
        provider=record["provider"],
        device=record.get("device"),
        metric_type=record["metric_type"],
        metric_value=record["metric_value"],
        unit=record.get("unit"),
        timestamp=record.get("timestamp"),
        data_quality=record.get("data_quality") or "unknown",
        is_clinically_validated=bool(record.get("is_clinically_validated")),
        original_metric_name=record.get("original_metric_name"),
        source_metadata=record.get("source_metadata"),
    )


@router.get("/providers", response_model=list[PhysiologyProviderInfo])
def list_providers() -> list[PhysiologyProviderInfo]:
    """List the available physiological data provider types."""
    return [PhysiologyProviderInfo(**entry) for entry in describe_providers()]


@router.get("/providers/{provider_name}/metrics", response_model=list[str])
def get_provider_metrics(
    provider_name: str,
    source_path: str | None = Query(None, description="Export path for the import provider"),
    device: str | None = Query(None),
) -> list[str]:
    """Return the canonical metrics a provider can supply."""
    options: dict = {}
    if source_path:
        options["source_path"] = source_path
    if device:
        options["device"] = device
    try:
        provider = create_provider(provider_name, **options)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not provider.connect():
        raise HTTPException(
            status_code=400,
            detail=f"Provider '{provider_name}' is not available. Check the source path.",
        )
    try:
        return provider.get_available_metrics()
    finally:
        provider.disconnect()


@router.post("/sync", response_model=PhysiologySyncResponse)
def sync_physiology(payload: PhysiologySyncRequest) -> PhysiologySyncResponse:
    """Connect to a provider, import its records and store them."""
    try:
        result = sync_from_provider(
            provider_name=payload.provider,
            start_time=payload.start_time,
            end_time=payload.end_time,
            options=payload.options,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ConnectionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return PhysiologySyncResponse(
        provider=result["provider"],
        fetched=result["fetched"],
        stored=result["stored"],
        skipped=result["skipped"],
        metrics=result["metrics"],
        estimated_stress=result["estimated_stress"],
        records=[_to_response(record) for record in result["records"]],
    )


@router.post(
    "/records",
    response_model=PhysiologicalRecordResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_physiology_record(record: PhysiologicalRecordCreate) -> PhysiologicalRecordResponse:
    """Store a single physiological record and derive an estimated stress value."""
    try:
        canonical = PhysiologicalRecord(
            provider=record.provider,
            device=record.device,
            metric_type=record.metric_type,
            metric_value=record.metric_value,
            unit=record.unit,
            timestamp=record.timestamp or datetime.now(timezone.utc),
            data_quality=record.data_quality or "unknown",
            is_clinically_validated=record.is_clinically_validated,
            original_metric_name=record.original_metric_name,
            source_metadata=record.source_metadata or {},
        )
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    stored = persist_records([canonical], dedupe=False)
    if not stored:
        raise HTTPException(status_code=500, detail="Failed to store record")

    derive_stress([canonical])
    return _to_response(stored[0])


@router.get("/records", response_model=list[PhysiologicalRecordResponse])
def list_physiology_records(
    provider: str | None = None,
    metric_type: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    limit: int = Query(100, ge=1, le=1000),
) -> list[PhysiologicalRecordResponse]:
    """Return physiological records, newest first."""
    records = list_records(
        provider=provider,
        metric_type=metric_type,
        start_time=start_time,
        end_time=end_time,
        limit=limit,
    )
    return [_to_response(record) for record in records]
