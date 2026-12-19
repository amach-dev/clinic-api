from typing import Annotated

from fastapi import APIRouter, Depends

from app.dependencies import (
    get_current_user,
    get_dashboard_service,
    get_permission_service,
)
from app.enums import PermissionKey
from app.models.user import User
from app.schemas.dashboard import DashboardSummaryResponse
from app.services.dashboard_service import DashboardService
from app.services.permission_service import PermissionService


router = APIRouter(
    prefix="/dashboard",
    tags=["Dashboard"],
)


@router.get(
    "/summary",
    response_model=DashboardSummaryResponse,
)
def get_dashboard_summary(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[DashboardService, Depends(get_dashboard_service)],
    permission_service: Annotated[
        PermissionService,
        Depends(get_permission_service),
    ],
) -> DashboardSummaryResponse:
    can_view_billing = permission_service.has_permission(
        user_id=current_user.id,
        role_id=current_user.role_id,
        permission_key=PermissionKey.BILLING_VIEW.value,
    )
    can_view_patients = permission_service.has_permission(
        user_id=current_user.id,
        role_id=current_user.role_id,
        permission_key=PermissionKey.PATIENTS_VIEW.value,
    )

    return service.get_summary(
        include_payments=can_view_billing,
        include_registered=can_view_patients,
    )
