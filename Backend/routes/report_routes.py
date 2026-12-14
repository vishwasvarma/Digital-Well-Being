"""Report API endpoints."""

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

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


@router.get("/{report_id}/export")
def export_report(report_id: str, format: str = "csv"):
    report = report_service.get_report(report_id)
    if report is None:
        # allow exporting an on-the-fly generated report when none stored
        report = report_service.generate_report()
    fmt = (format or "csv").lower()
    try:
        if fmt == "csv":
            data = report_service.export_report_csv(report)
            media_type = "text/csv"
            ext = "csv"
        elif fmt == "excel" or fmt == "xlsx":
            data = report_service.export_report_excel(report)
            media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            ext = "xlsx"
        elif fmt == "pdf":
            data = report_service.export_report_pdf(report)
            media_type = "application/pdf"
            ext = "pdf"
        else:
            raise HTTPException(status_code=400, detail="Unsupported format. Use csv, excel, or pdf.")
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    filename = f"{report.get('report_id', 'report')}.{ext}"
    return Response(content=data, media_type=media_type, headers={"Content-Disposition": f'attachment; filename="{filename}"'})
