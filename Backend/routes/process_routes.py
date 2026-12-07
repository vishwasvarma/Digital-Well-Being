"""Process monitoring API endpoints."""

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import ProcessRecord
from ..schemas import ProcessRecordCreate, ProcessRecordResponse

router = APIRouter(prefix="/api/processes", tags=["processes"])


def _to_response(record: ProcessRecord) -> ProcessRecordResponse:
    return ProcessRecordResponse(
        id=record.id,
        process_id=record.process_id,
        process_name=record.process_name,
        parent_pid=record.parent_pid,
        executable_name=record.executable_name,
        process_status=record.process_status,
        executable_path=record.executable_path,
        creation_time=record.creation_time,
        running_time=record.running_time,
        active_window_title=record.active_window_title,
        window_handle=record.window_handle,
        cpu_usage_percent=record.cpu_usage_percent,
        memory_usage_mb=record.memory_usage_mb,
        timestamp=record.timestamp,
    )


@router.post("", response_model=list[ProcessRecordResponse], status_code=status.HTTP_201_CREATED)
def create_processes(
    records: list[ProcessRecordCreate],
    db: Annotated[Session, Depends(get_db)],
) -> list[ProcessRecordResponse]:
    """Store one or more process monitoring samples."""
    created: list[ProcessRecordResponse] = []
    for record in records:
        timestamp = record.timestamp or datetime.now(timezone.utc)
        entity = ProcessRecord(
            process_id=record.process_id,
            process_name=record.process_name,
            parent_pid=record.parent_pid,
            executable_name=record.executable_name,
            process_status=record.process_status,
            executable_path=record.executable_path,
            creation_time=record.creation_time,
            running_time=record.running_time,
            active_window_title=record.active_window_title,
            window_handle=record.window_handle,
            cpu_usage_percent=record.cpu_usage_percent,
            memory_usage_mb=record.memory_usage_mb,
            timestamp=timestamp,
        )
        db.add(entity)
        db.commit()
        db.refresh(entity)
        created.append(_to_response(entity))
    return created


@router.get("", response_model=list[ProcessRecordResponse])
def list_processes(
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(100, ge=1, le=1000),
    skip: int = Query(0, ge=0),
) -> list[ProcessRecordResponse]:
    """Return stored process monitoring samples, newest first."""
    records = (
        db.query(ProcessRecord)
        .order_by(ProcessRecord.timestamp.desc(), ProcessRecord.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return [_to_response(record) for record in records]