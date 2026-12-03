from datetime import date
from typing import Annotated, Literal

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Query,
    status,
)

from app.core.websocket_manager import websocket_manager
from app.enums import PermissionKey, RealtimeEntity, RealtimeEvent
from app.models.user import User
from app.schemas.billing import (
    BillingResponse,
    BillingUpdate,
    BillingListResponse,
    BillingSummaryResponse,
)

from app.services.billing_service import BillingService
from app.services.billing_realtime_service import BillingRealtimeService
from app.dependencies import (
    get_billing_realtime_service,
    get_billing_service,
    get_current_user,
    get_pagination,
    require_permission,
)


router = APIRouter(
    prefix="/billings",
    tags=["Billings"]
)


@router.get(
    "/",
    response_model=BillingListResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.BILLING_VIEW.value))
    ]
)
def get_billings(
    pagination: Annotated[dict, Depends(get_pagination)],
    service: Annotated[BillingService, Depends(get_billing_service)],
    search: str | None = None,
    status_filter: Literal["all", "paid", "unpaid"] = Query(
        default="all",
        alias="status"
    ),
    date_from: date | None = None,
    date_to: date | None = None,
):
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="date_from must be on or before date_to"
        )

    items, total_count, total_unpaid = service.get_billings(
        search=search,
        status=status_filter,
        date_from=date_from,
        date_to=date_to,
        page=pagination["page"],
        limit=pagination["limit"]
    )
    return {
        "items": items,
        "total_count": total_count,
        "page": pagination["page"],
        "limit": pagination["limit"],
        "total_unpaid": total_unpaid,
    }


@router.get(
    "/summary",
    response_model=BillingSummaryResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.BILLING_VIEW.value))
    ]
)
def get_billing_summary(
    service: Annotated[BillingService, Depends(get_billing_service)],
    date_from: date | None = None,
    date_to: date | None = None,
):
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="date_from must be on or before date_to"
        )

    return service.get_summary(date_from, date_to)


@router.get(
    "/unpaid/count",
    dependencies=[
        Depends(require_permission(PermissionKey.BILLING_VIEW.value))
    ]
)
def get_unpaid_billing_count(
    service: Annotated[BillingService, Depends(get_billing_service)]
):
    return {"count": service.get_unpaid_count()}


@router.get(
    "/visit/{visit_id}",
    response_model=BillingResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.BILLING_VIEW.value))
    ]
)
def get_visit_billing(
    visit_id: int,
    service: Annotated[
        BillingService,
        Depends(get_billing_service)
    ]
):
    billing = service.get_visit_billing(visit_id)

    if billing is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Billing not found"
        )

    return billing


@router.get(
    "/{billing_id}",
    response_model=BillingResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.BILLING_VIEW.value))
    ]
)
def get_billing(
    billing_id: int,
    service: Annotated[
        BillingService,
        Depends(get_billing_service)
    ]
):
    billing = service.get_billing(billing_id)

    if billing is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Billing not found"
        )

    return billing


@router.patch(
    "/{billing_id}",
    response_model=BillingResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.BILLING_EDIT.value))
    ]
)
def update_billing(
    billing_id: int,
    billing_data: BillingUpdate,
    background_tasks: BackgroundTasks,
    service: Annotated[
        BillingService,
        Depends(get_billing_service)
    ]
):
    billing = service.update_billing(
        billing_id,
        billing_data
    )

    if billing is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Billing not found"
        )

    background_tasks.add_task(
        websocket_manager.broadcast,
        {
            "type": RealtimeEvent.BILLINGS_UPDATED.value,
            "entity": RealtimeEntity.BILLINGS.value,
            "entity_id": billing.id,
        }
    )

    return billing


@router.post(
    "/{billing_id}/pay",
    response_model=BillingResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.BILLING_PAY.value))
    ]
)
def pay_billing(
    billing_id: int,
    background_tasks: BackgroundTasks,
    service: Annotated[
        BillingService,
        Depends(get_billing_service)
    ],
    realtime_service: Annotated[
        BillingRealtimeService,
        Depends(get_billing_realtime_service),
    ],
    current_user: Annotated[
        User,
        Depends(get_current_user),
    ],
):

    billing = service.pay_billing(billing_id)

    if billing is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Billing not found"
        )

    if billing is False:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Billing is already paid"
        )

    realtime_service.publish_paid(
        billing_id=billing.id,
        payer_user_id=current_user.id,
    )

    background_tasks.add_task(
        websocket_manager.broadcast,
        {
            "type": RealtimeEvent.BILLINGS_PAY.value,
            "entity": RealtimeEntity.BILLINGS.value,
            "entity_id": billing.id,
        }
    )

    return billing