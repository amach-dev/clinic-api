from datetime import date
from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    status,
    Query,
)

from app.core.websocket_manager import websocket_manager
from app.enums import PermissionKey, RealtimeEntity, RealtimeEvent
from app.dependencies import (
    get_doctor_service,
    get_pagination,
    require_permission,
    get_current_user,
)

from app.schemas.doctor import (
    DoctorCreate,
    DoctorUpdate,
    DoctorResponse,
    DoctorListResponse,
    DoctorOptionResponse,
    DoctorStatusUpdate,
    DoctorUserLinkUpdate,
    DoctorProfileResponse,
)

from app.services.doctor_service import (
    DoctorService,
    DoctorRuleError,
    DoctorUserNotFoundError,
    DoctorUserInactiveError,
    DoctorUserRoleError,
    DoctorUserAlreadyLinkedError,
    DoctorConflictError,
    DoctorHasUpcomingAppointmentsError,
)


router = APIRouter(
    prefix="/doctors",
    tags=["Doctors"]
)


def _publish_doctors_updated(
    background_tasks: BackgroundTasks,
    doctor_id: int,
) -> None:
    background_tasks.add_task(
        websocket_manager.broadcast,
        {
            "type": RealtimeEvent.DOCTORS_UPDATED.value,
            "entity": RealtimeEntity.DOCTORS.value,
            "entity_id": doctor_id,
        },
    )


# ---------------------------------------------------------
# Error handler
# ---------------------------------------------------------

def handle_doctor_error(error: DoctorRuleError):

    if isinstance(error, DoctorUserNotFoundError):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        )

    if isinstance(error, DoctorUserInactiveError):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        )

    if isinstance(error, DoctorUserRoleError):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        )

    if isinstance(error, DoctorUserAlreadyLinkedError):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        )

    if isinstance(error, DoctorHasUpcomingAppointmentsError):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        )

    if isinstance(error, DoctorConflictError):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        )

    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="An unexpected doctor error occurred",
    )


# ---------------------------------------------------------
# Create doctor
# ---------------------------------------------------------

@router.post(
    "/",
    response_model=DoctorResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[
        Depends(require_permission(PermissionKey.DOCTORS_CREATE.value))
    ]
)
def create_doctor(
    doctor_data: DoctorCreate,
    background_tasks: BackgroundTasks,

    service: Annotated[
        DoctorService,
        Depends(get_doctor_service)
    ],
):

    try:
        doctor = service.create_doctor(doctor_data)
        _publish_doctors_updated(background_tasks, doctor.id)
        return doctor

    except DoctorRuleError as error:
        handle_doctor_error(error)


# ---------------------------------------------------------
# Doctor options
# Must be declared before /{doctor_id}
# ---------------------------------------------------------

@router.get(
    "/options",
    response_model=list[DoctorOptionResponse],
    dependencies=[
        Depends(get_current_user)
    ]
)
def get_doctor_options(
    service: Annotated[
        DoctorService,
        Depends(get_doctor_service)
    ],

    search: str | None = Query(default=None, max_length=100),

    specialization: str | None = Query(
        default=None,
        max_length=100
    ),

    appointment_date: date | None = Query(default=None),

    limit: int = Query(default=50, ge=1, le=100),
):

    return service.get_doctor_options(
        search=search,
        specialization=specialization,
        limit=limit,
        appointment_date=appointment_date,
    )


@router.get(
    "/{doctor_id}/profile",
    response_model=DoctorProfileResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.DOCTORS_VIEW.value))
    ]
)
def get_doctor_profile(
    doctor_id: int,
    service: Annotated[
        DoctorService,
        Depends(get_doctor_service)
    ],
):
    profile = service.get_doctor_profile(doctor_id)

    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Doctor not found",
        )

    return profile


# ---------------------------------------------------------
# List doctors
# ---------------------------------------------------------

@router.get(
    "/",
    response_model=DoctorListResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.DOCTORS_VIEW.value))
    ]
)
def get_doctors(
    pagination: Annotated[
        dict,
        Depends(get_pagination)
    ],

    service: Annotated[
        DoctorService,
        Depends(get_doctor_service)
    ],

    search: str | None = Query(default=None, max_length=100),

    specialization: str | None = Query(
        default=None,
        max_length=100
    ),

    is_active: bool | None = Query(default=None),
):

    return service.get_doctors(
        page=pagination["page"],
        limit=pagination["limit"],
        search=search,
        specialization=specialization,
        is_active=is_active,
    )


# ---------------------------------------------------------
# Get doctor
# ---------------------------------------------------------

@router.get(
    "/{doctor_id}",
    response_model=DoctorResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.DOCTORS_VIEW.value))
    ]
)
def get_doctor(
    doctor_id: int,

    service: Annotated[
        DoctorService,
        Depends(get_doctor_service)
    ],
):

    doctor = service.get_doctor(doctor_id)

    if doctor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Doctor not found",
        )

    return doctor


# ---------------------------------------------------------
# Update doctor
# ---------------------------------------------------------

@router.patch(
    "/{doctor_id}",
    response_model=DoctorResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.DOCTORS_EDIT.value))
    ]
)
def update_doctor(
    doctor_id: int,
    doctor_data: DoctorUpdate,
    background_tasks: BackgroundTasks,

    service: Annotated[
        DoctorService,
        Depends(get_doctor_service)
    ],
):

    try:
        doctor = service.update_doctor(
            doctor_id,
            doctor_data,
        )

    except DoctorRuleError as error:
        handle_doctor_error(error)

    if doctor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Doctor not found",
        )

    _publish_doctors_updated(background_tasks, doctor.id)
    return doctor


@router.patch(
    "/{doctor_id}/user",
    response_model=DoctorResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.DOCTORS_EDIT.value))
    ]
)
def set_doctor_user(
    doctor_id: int,
    data: DoctorUserLinkUpdate,
    background_tasks: BackgroundTasks,

    service: Annotated[
        DoctorService,
        Depends(get_doctor_service)
    ],
):

    try:
        doctor = service.set_doctor_user(
            doctor_id=doctor_id,
            user_id=data.user_id,
        )

    except DoctorRuleError as error:
        handle_doctor_error(error)

    if doctor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Doctor not found",
        )

    _publish_doctors_updated(background_tasks, doctor.id)
    return doctor


# ---------------------------------------------------------
# Activate / Deactivate doctor
# ---------------------------------------------------------

@router.patch(
    "/{doctor_id}/status",
    response_model=DoctorResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.DOCTORS_EDIT.value))
    ]
)
def update_doctor_status(
    doctor_id: int,
    data: DoctorStatusUpdate,
    background_tasks: BackgroundTasks,

    service: Annotated[
        DoctorService,
        Depends(get_doctor_service)
    ],
):

    try:
        doctor = service.set_doctor_active(
            doctor_id=doctor_id,
            is_active=data.is_active,
        )

    except DoctorRuleError as error:
        handle_doctor_error(error)

    if doctor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Doctor not found",
        )

    _publish_doctors_updated(background_tasks, doctor.id)
    return doctor