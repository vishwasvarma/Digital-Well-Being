"""Alert API endpoints."""

from fastapi import APIRouter, HTTPException, Query

from ..schemas import (
    AlertEvaluationResponse,
    NotificationCreate,
    NotificationResponse,
)
from ..services import notification_service

router = APIRouter(prefix="/api/alerts", tags=["alerts"])


@router.get("", response_model=list[NotificationResponse])
def list_alerts(
    limit: int = Query(50, ge=1, le=500),
    unread_only: bool = False,
) -> list[NotificationResponse]:
    return [
        NotificationResponse(**row)
        for row in notification_service.list_notifications(limit=limit, unread_only=unread_only)
    ]


@router.post("", response_model=NotificationResponse, status_code=201)
def create_alert(payload: NotificationCreate) -> NotificationResponse:
    return NotificationResponse(
        **notification_service.create_notification(
            payload.notification_type,
            payload.message,
        )
    )


@router.post("/evaluate", response_model=AlertEvaluationResponse)
def evaluate_alerts() -> AlertEvaluationResponse:
    return AlertEvaluationResponse(**notification_service.evaluate_alerts())


@router.post("/{notification_id}/read", response_model=NotificationResponse)
def mark_alert_read(notification_id: int) -> NotificationResponse:
    record = notification_service.mark_read(notification_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Notification not found")
    return NotificationResponse(**record)
