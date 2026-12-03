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
from app.schemas.lab_order import (
    LabOrderResponse,
    LabOrderUpdate
)

from app.services.lab_order_service import LabOrderService
from app.dependencies import (
    get_lab_order_service,
    get_pagination,
    require_permission,
)


router = APIRouter(
    prefix="/lab-orders",
    tags=["Lab Orders"]
)


@router.get(
    "/",
    response_model=list[LabOrderResponse],
    dependencies=[
        Depends(require_permission(PermissionKey.LAB_ORDERS_VIEW.value))
    ]
)
def get_lab_orders(
    pagination: Annotated[dict, Depends(get_pagination)],
    service: Annotated[
        LabOrderService,
        Depends(get_lab_order_service)
    ]
):
    return service.get_lab_orders(
        pagination["skip"],
        pagination["limit"]
    )


@router.get(
    "/visit/{visit_id}",
    response_model=list[LabOrderResponse],
    dependencies=[
        Depends(require_permission(PermissionKey.LAB_ORDERS_VIEW.value))
    ]
)
def get_visit_lab_orders(
    visit_id: int,
    service: Annotated[
        LabOrderService,
        Depends(get_lab_order_service)
    ]
):
    return service.get_visit_lab_orders(visit_id)


@router.get(
    "/{order_id}",
    response_model=LabOrderResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.LAB_ORDERS_VIEW.value))
    ]
)
def get_lab_order(
    order_id: int,
    service: Annotated[
        LabOrderService,
        Depends(get_lab_order_service)
    ]
):
    order = service.get_lab_order(order_id)

    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lab order not found"
        )

    return order


@router.patch(
    "/{order_id}",
    response_model=LabOrderResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.LAB_ORDERS_EDIT.value))
    ]
)
def update_lab_order(
    order_id: int,
    order_data: LabOrderUpdate,
    background_tasks: BackgroundTasks,
    service: Annotated[
        LabOrderService,
        Depends(get_lab_order_service)
    ]
):
    order = service.update_lab_order(order_id, order_data)

    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lab order not found"
        )

    background_tasks.add_task(
        websocket_manager.broadcast,
        {
            "type": RealtimeEvent.LAB_ORDERS_UPDATED.value,
            "entity": RealtimeEntity.LAB_ORDERS.value,
            "entity_id": order.id,
        }
    )

    return order