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
from app.schemas.visit import VisitResponse, VisitUpdate
from app.services.visit_service import VisitService
from app.dependencies import (
    get_visit_service,
    get_pagination,
    require_permission,
)


router = APIRouter(
    prefix="/visits",
    tags=["Visits"]
)


@router.get(
    "/",
    response_model=list[VisitResponse],
    dependencies=[
        Depends(require_permission(PermissionKey.VISITS_VIEW.value))
    ]
)
def get_visits(
    pagination: Annotated[dict, Depends(get_pagination)],
    service: Annotated[VisitService, Depends(get_visit_service)]
):

    return service.get_visits(
        pagination["skip"],
        pagination["limit"]
    )


@router.get(
    "/appointment/{appointment_id}",
    response_model=VisitResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.VISITS_VIEW.value))
    ]
)
def get_visit_by_appointment(
    appointment_id: int,
    service: Annotated[VisitService, Depends(get_visit_service)]
):

    visit = service.get_visit_by_appointment(appointment_id)

    if visit is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Visit not found"
        )

    return visit


@router.get(
    "/{visit_id}",
    response_model=VisitResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.VISITS_VIEW.value))
    ]
)
def get_visit(
    visit_id: int,
    service: Annotated[VisitService, Depends(get_visit_service)]
):

    visit = service.get_visit(visit_id)

    if visit is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Visit not found"
        )

    return visit


@router.patch(
    "/{visit_id}",
    response_model=VisitResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.VISITS_EDIT.value))
    ]
)
def update_visit(
    visit_id: int,
    visit_data: VisitUpdate,
    background_tasks: BackgroundTasks,
    service: Annotated[VisitService, Depends(get_visit_service)]
):

    visit = service.update_visit(visit_id, visit_data)

    if visit is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Visit not found"
        )

    background_tasks.add_task(
        websocket_manager.broadcast,
        {
            "type": RealtimeEvent.VISITS_UPDATED.value,
            "entity": RealtimeEntity.VISITS.value,
            "entity_id": visit.id,
        }
    )

    return visit