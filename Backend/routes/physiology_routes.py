"""Physiological data ingestion and retrieval API endpoints."""

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from .. import session_store
from ..database import get_db
from ..models import PhysiologicalRecord
from ..schemas import PhysiologicalRecordCreate, PhysiologicalRecordResponse
from ..services.stress_service import add_stress_record, estimate_stress

router = APIRouter(prefix="/api/physiology", tags=["physiology"])


@router.post("/records", response_model=PhysiologicalRecordResponse, status_code=status.HTTP_201_CREATED)
def create_physiology_record(
    record: PhysiologicalRecordCreate,
    db: Annotated[Session, Depends(get_db)],
) -> PhysiologicalRecordResponse:
    """Store a physiological record and derive an estimated stress value."""
    entity = PhysiologicalRecord(
        provider=record.provider,
        metric_type=record.metric_type,
        metric_value=record.metric_value,
        unit=record.unit,
        timestamp=record.timestamp or datetime.now(timezone.utc),
        source_metadata=record.source_metadata,
    )
    db.add(entity)
    db.commit()
    db.refresh(entity)

    sessions = session_store.list_sessions(limit=50)
    active = [s for s in sessions if (s.get("session_status") or "") == "active"]
    stress = estimate_stress(active, [entity.__dict__])
    add_stress_record(
        estimated_stress=stress["estimated_stress"],
        stress_category=stress["stress_category"],
        model_version=stress["model_version"],
        confidence=stress["confidence"],
        timestamp=entity.timestamp,
    )

    return PhysiologicalRecordResponse(
        id=entity.id,
        provider=entity.provider,
        metric_type=entity.metric_type,
        metric_value=entity.metric_value,
        unit=entity.unit,
        timestamp=entity.timestamp,
        source_metadata=entity.source_metadata,
    )


@router.get("/records", response_model=list[PhysiologicalRecordResponse])
def list_physiology_records(
    provider: str | None = None,
    metric_type: str | None = None,
    limit: int = 100,
) -> list[PhysiologicalRecordResponse]:
    """Return physiological records, newest first."""
    from ..database import SessionLocal

    db = SessionLocal()
    try:
        query = db.query(PhysiologicalRecord).order_by(PhysiologicalRecord.timestamp.desc())
        if provider is not None:
            query = query.filter(PhysiologicalRecord.provider == provider)
        if metric_type is not None:
            query = query.filter(PhysiologicalRecord.metric_type == metric_type)
        records = query.limit(limit).all()
        return [
            PhysiologicalRecordResponse(
                id=record.id,
                provider=record.provider,
                metric_type=record.metric_type,
                metric_value=record.metric_value,
                unit=record.unit,
                timestamp=record.timestamp,
                source_metadata=record.source_metadata,
            )
            for record in records
        ]
    finally:
        db.close()