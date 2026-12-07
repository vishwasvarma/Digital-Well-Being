"""Report API endpoints."""

from fastapi import APIRouter

from ..schemas import ReportGenerateRequest, ReportResponse
from ..services import report_service

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("", response_model=list[ReportResponse])
def list_reports() -> list[ReportResponse]:
    """Return generated reports."""
    return [ReportResponse(**report) for report in report_service.list_reports()]


@router.post("/generate", response_model=ReportResponse)
def generate_report_endpoint(payload: ReportGenerateRequest) -> ReportResponse:
    """Generate a well-being report for the requested period."""
    report = report_service.generate_report(start_time=payload.start_time, end_time=payload.end_time)
    return ReportResponse(**report)