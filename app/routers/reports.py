from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.dependencies import get_report_service, require_permission
from app.enums import PermissionKey
from app.schemas.report import ReportSummaryResponse
from app.services.report_service import ReportService


router = APIRouter(
    prefix="/reports",
    tags=["Reports"],
)


@router.get(
    "/summary",
    response_model=ReportSummaryResponse,
    dependencies=[Depends(require_permission(PermissionKey.REPORTS_VIEW.value))],
)
def get_report_summary(
    start_date: date,
    end_date: date,
    service: Annotated[ReportService, Depends(get_report_service)],
) -> ReportSummaryResponse:
    """Return statistics for [start_date, end_date), compared with the prior period."""
    if start_date >= end_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="start_date must be earlier than end_date",
        )
    return service.get_summary(start_date, end_date)
