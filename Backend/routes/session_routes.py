"""Gaming session API endpoints."""

from fastapi import APIRouter, HTTPException, Query

from .. import session_store
from ..schemas import SessionCreate, SessionResponse

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


def _to_response(row: dict) -> SessionResponse:
    return SessionResponse(
        session_id=int(row["id"]),
        game_id=None,
        game_name=row.get("game_name"),
        process_id=row.get("primary_process_id"),
        start_time=row.get("start_time"),
        end_time=row.get("end_time"),
        duration_seconds=float(row.get("duration_seconds") or 0.0),
        session_status=row.get("session_status") or "active",
        detection_source=row.get("detection_source"),
        confidence=row.get("confidence"),
        resource_summary=row.get("resource_summary"),
    )


@router.get("", response_model=list[SessionResponse])
def list_sessions(
    limit: int = Query(50, ge=1, le=2000),
    status_filter: str | None = Query(None, alias="status"),
) -> list[SessionResponse]:
    """Return gaming sessions, newest first."""
    sessions = session_store.list_sessions(limit=limit, status=status_filter)
    return [_to_response(session) for session in sessions]


@router.post("", response_model=SessionResponse, status_code=201)
def create_session(payload: SessionCreate) -> SessionResponse:
    """Create a new gaming session record."""
    session_id = session_store.create_session(
        {
            "session_key": payload.session_key,
            "game_name": payload.game_name,
            "primary_process_id": payload.primary_process_id,
            "process_ids": sorted(set(payload.process_ids or [])),
            "start_time": payload.start_time,
            "end_time": payload.end_time,
            "duration_seconds": payload.duration_seconds,
            "session_status": payload.session_status,
            "detection_source": payload.detection_source,
            "confidence": payload.confidence,
            "resource_summary": payload.resource_summary or {},
        }
    )
    return _to_response(
        {
            "id": session_id,
            "game_name": payload.game_name,
            "primary_process_id": payload.primary_process_id,
            "process_ids": sorted(set(payload.process_ids or [])),
            "start_time": payload.start_time,
            "end_time": payload.end_time,
            "duration_seconds": payload.duration_seconds,
            "session_status": payload.session_status,
            "detection_source": payload.detection_source,
            "confidence": payload.confidence,
            "resource_summary": payload.resource_summary or {},
        }
    )


@router.get("/{session_id}", response_model=SessionResponse)
def get_session(session_id: int) -> SessionResponse:
    """Return a single gaming session by id."""
    session = session_store.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return _to_response(session)