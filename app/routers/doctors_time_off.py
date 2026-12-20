from typing import Annotated
from datetime import date

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    status,
    Query,
    Response,
)

from app.core.websocket_manager import websocket_manager
from app.enums import PermissionKey, RealtimeEntity, RealtimeEvent
from app.dependencies import (
    get_doctor_time_off_service,
    get_pagination,
    require_permission,
)

from app.schemas.doctor_time_off import (
    DoctorTimeOffCreate,
    DoctorTimeOffUpdate,
    DoctorTimeOffResponse,
    DoctorTimeOffListResponse,
)

from app.services.doctor_time_off_service import (
    DoctorTimeOffService,
    DoctorTimeOffRuleError,
    DoctorTimeOffOverlapError,
    DoctorTimeOffAppointmentConflictError,
    DoctorTimeOffInvalidPeriodError,
)


router = APIRouter(
    prefix="/doctors/{doctor_id}/time-offs",
    tags=["Doctor Time Off"],
)

all_time_offs_router = APIRouter(
    prefix="/doctors/time-offs",
    tags=["Doctor Time Off"],
)


def _publish_time_offs_updated(
    background_tasks: BackgroundTasks,
    time_off_id: int,
) -> None:
    background_tasks.add_task(
        websocket_manager.broadcast,
        {
            "type": RealtimeEvent.DOCTOR_TIME_OFFS_UPDATED.value,
            "entity": RealtimeEntity.DOCTOR_TIME_OFFS.value,
            "entity_id": time_off_id,
        },
    )


# ---------------------------------------------------------
# Error handler
# ---------------------------------------------------------

def handle_time_off_error(
    error: DoctorTimeOffRuleError
):

    if isinstance(error, DoctorTimeOffOverlapError):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        )

    if isinstance(error, DoctorTimeOffInvalidPeriodError):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        )

    if isinstance(
        error,
        DoctorTimeOffAppointmentConflictError
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        )

    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="An unexpected doctor time-off error occurred",
    )


@all_time_offs_router.get(
    "/",
    response_model=DoctorTimeOffListResponse,
    dependencies=[
        Depends(
            require_permission(
                PermissionKey.DOCTOR_TIME_OFF_VIEW.value
            )
        )
    ],
)
def get_all_doctor_time_offs(
    pagination: Annotated[dict, Depends(get_pagination)],
    service: Annotated[
        DoctorTimeOffService,
        Depends(get_doctor_time_off_service)
    ],
    search: str | None = Query(default=None, max_length=100),
) -> DoctorTimeOffListResponse:
    return service.get_all_time_offs(
        page=pagination["page"],
        limit=pagination["limit"],
        search=search,
    )


# ---------------------------------------------------------
# Create time off
# ---------------------------------------------------------

@router.post(
    "/",
    response_model=DoctorTimeOffResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[
        Depends(
            require_permission(
                PermissionKey.DOCTOR_TIME_OFF_CREATE.value
            )
        )
    ]
)
def create_doctor_time_off(
    doctor_id: int,
    time_off_data: DoctorTimeOffCreate,
    background_tasks: BackgroundTasks,

    service: Annotated[
        DoctorTimeOffService,
        Depends(get_doctor_time_off_service)
    ],
):

    try:
        time_off = service.create_time_off(
            doctor_id=doctor_id,
            time_off_data=time_off_data,
        )

    except DoctorTimeOffRuleError as error:
        handle_time_off_error(error)

    if time_off is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Doctor not found",
        )

    _publish_time_offs_updated(background_tasks, time_off.id)
    return time_off


# ---------------------------------------------------------
# Get doctor time offs
# ---------------------------------------------------------

@router.get(
    "/",
    response_model=list[DoctorTimeOffResponse],
    dependencies=[
        Depends(
            require_permission(
                PermissionKey.DOCTOR_TIME_OFF_VIEW.value
            )
        )
    ]
)
def get_doctor_time_offs(
    doctor_id: int,

    service: Annotated[
        DoctorTimeOffService,
        Depends(get_doctor_time_off_service)
    ],

    start_from: date | None = Query(default=None),

    end_before: date | None = Query(default=None),
):

    if (
        start_from is not None
        and end_before is not None
        and start_from >= end_before
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="start_from must be before end_before",
        )

    time_offs = service.get_doctor_time_offs(
        doctor_id=doctor_id,
        start_from=start_from,
        end_before=end_before,
    )

    if time_offs is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Doctor not found",
        )

    return time_offs


# ---------------------------------------------------------
# Update time off
# ---------------------------------------------------------

@router.patch(
    "/{time_off_id}",
    response_model=DoctorTimeOffResponse,
    dependencies=[
        Depends(
            require_permission(
                PermissionKey.DOCTOR_TIME_OFF_EDIT.value
            )
        )
    ]
)
def update_doctor_time_off(
    doctor_id: int,
    time_off_id: int,
    time_off_data: DoctorTimeOffUpdate,
    background_tasks: BackgroundTasks,

    service: Annotated[
        DoctorTimeOffService,
        Depends(get_doctor_time_off_service)
    ],
):

    try:
        time_off = service.update_time_off(
            doctor_id=doctor_id,
            time_off_id=time_off_id,
            time_off_data=time_off_data,
        )

    except DoctorTimeOffRuleError as error:
        handle_time_off_error(error)

    if time_off is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Doctor or time-off record not found",
        )

    _publish_time_offs_updated(background_tasks, time_off.id)
    return time_off


# ---------------------------------------------------------
# Delete time off
# ---------------------------------------------------------

@router.delete(
    "/{time_off_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[
        Depends(
            require_permission(
                PermissionKey.DOCTOR_TIME_OFF_DELETE.value
            )
        )
    ]
)
def delete_doctor_time_off(
    doctor_id: int,
    time_off_id: int,
    background_tasks: BackgroundTasks,

    service: Annotated[
        DoctorTimeOffService,
        Depends(get_doctor_time_off_service)
    ],
):

    deleted = service.delete_time_off(
        doctor_id=doctor_id,
        time_off_id=time_off_id,
    )

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Doctor or time-off record not found",
        )

    _publish_time_offs_updated(background_tasks, time_off_id)
    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )