from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.schemas.billing import (
    BillingResponse,
    BillingUpdate
)

from app.services.billing_service import BillingService
from app.dependencies import (
    get_billing_service,
    get_pagination,
    require_permission,
)


router = APIRouter(
    prefix="/billings",
    tags=["Billings"]
)


@router.get(
    "/",
    response_model=list[BillingResponse],
    dependencies=[
        Depends(require_permission("billing.view"))
    ]
)
def get_billings(
    pagination: Annotated[dict, Depends(get_pagination)],
    service: Annotated[
        BillingService,
        Depends(get_billing_service)
    ]
):
    return service.get_billings(
        pagination["skip"],
        pagination["limit"]
    )


@router.get(
    "/visit/{visit_id}",
    response_model=BillingResponse,
    dependencies=[
        Depends(require_permission("billing.view"))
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
        Depends(require_permission("billing.view"))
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
        Depends(require_permission("billing.edit"))
    ]
)
def update_billing(
    billing_id: int,
    billing_data: BillingUpdate,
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

    return billing


@router.post(
    "/{billing_id}/pay",
    response_model=BillingResponse,
    dependencies=[
        Depends(require_permission("billing.pay"))
    ]
)
def pay_billing(
    billing_id: int,
    service: Annotated[
        BillingService,
        Depends(get_billing_service)
    ]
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

    return billing