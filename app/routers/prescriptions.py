from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    status,
)

from app.core.websocket_manager import websocket_manager
from app.enums import PermissionKey, RealtimeEntity, RealtimeEvent
from app.schemas.prescription import (
    PrescriptionResponse,
    PrescriptionUpdate
)

from app.services.prescription_service import PrescriptionService
from app.dependencies import (
    get_prescription_service,
    get_pagination,
    require_permission,
)


router = APIRouter(
    prefix="/prescriptions",
    tags=["Prescriptions"]
)


@router.get(
    "/",
    response_model=list[PrescriptionResponse],
    dependencies=[
        Depends(require_permission(PermissionKey.PRESCRIPTIONS_VIEW.value))
    ]
)
def get_prescriptions(
    pagination: Annotated[dict, Depends(get_pagination)],
    service: Annotated[
        PrescriptionService,
        Depends(get_prescription_service)
    ]
):
    return service.get_prescriptions(
        pagination["skip"],
        pagination["limit"]
    )


@router.get(
    "/visit/{visit_id}",
    response_model=list[PrescriptionResponse],
    dependencies=[
        Depends(require_permission(PermissionKey.PRESCRIPTIONS_VIEW.value))
    ]
)
def get_visit_prescriptions(
    visit_id: int,
    service: Annotated[
        PrescriptionService,
        Depends(get_prescription_service)
    ]
):
    return service.get_visit_prescriptions(visit_id)


@router.get(
    "/{prescription_id}",
    response_model=PrescriptionResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.PRESCRIPTIONS_VIEW.value))
    ]
)
def get_prescription(
    prescription_id: int,
    service: Annotated[
        PrescriptionService,
        Depends(get_prescription_service)
    ]
):
    prescription = service.get_prescription(prescription_id)

    if prescription is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Prescription not found"
        )

    return prescription


@router.patch(
    "/{prescription_id}",
    response_model=PrescriptionResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.PRESCRIPTIONS_EDIT.value))
    ]
)
def update_prescription(
    prescription_id: int,
    prescription_data: PrescriptionUpdate,
    background_tasks: BackgroundTasks,
    service: Annotated[
        PrescriptionService,
        Depends(get_prescription_service)
    ]
):
    prescription = service.update_prescription(
        prescription_id,
        prescription_data
    )

    if prescription is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Prescription not found"
        )

    background_tasks.add_task(
        websocket_manager.broadcast,
        {
            "type": RealtimeEvent.PRESCRIPTIONS_UPDATED.value,
            "entity": RealtimeEntity.PRESCRIPTIONS.value,
            "entity_id": prescription.id,
        }
    )

    return prescription