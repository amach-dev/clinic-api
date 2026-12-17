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
from app.enums import (
    AppointmentStatus,
    PermissionKey,
    RealtimeEntity,
    RealtimeEvent,
)
from app.models.user import User
from app.schemas.appointment import (
    AppointmentCreate,
    AppointmentResponse,
    AppointmentUpdate,
    AppointmentListResponse
)

from app.services.appointment_service import (
    AppointmentService,
    AppointmentRuleError,
    AppointmentInPastError,
    OutsideWorkingHoursError,
    AppointmentConflictError,
    AppointmentNotScheduledError,
    WorkingHoursConfigurationError,
    AppointmentDeletionConflictError,
    AppointmentDoctorNotFoundError,
    AppointmentDoctorInactiveError,
    DoctorTimeOffConflictError,
    AppointmentConcurrentModificationError,
)
from app.services.appointment_realtime_service import AppointmentRealtimeService
from app.dependencies import (
    get_appointment_service,
    get_appointment_completion_service,
    get_appointment_realtime_service,
    get_current_user,
    get_pagination,
    require_permission,
)

from app.schemas.appointment_completion import (
    AppointmentCompletionRequest,
    AppointmentCompletionResponse
)
from app.schemas.appointment_details import AppointmentDetailsResponse

from app.services.appointment_completion_service import (
    AppointmentCompletionService
)


router = APIRouter(
    prefix="/appointments",
    tags=["Appointments"]
)

def handle_appointment_error(error: AppointmentRuleError):

    if isinstance(error, AppointmentInPastError):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        )

    if isinstance(error, OutsideWorkingHoursError):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        )

    if isinstance(error, AppointmentConflictError):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        )

    if isinstance(error, AppointmentNotScheduledError):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        )

    if isinstance(error, WorkingHoursConfigurationError):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Clinic working hours are not configured correctly",
        )
    if isinstance(error, AppointmentDoctorNotFoundError):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        )

    if isinstance(error, AppointmentDoctorInactiveError):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        )

    if isinstance(error, AppointmentConcurrentModificationError):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        )

    if isinstance(error, DoctorTimeOffConflictError):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        )
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="An unexpected appointment error occurred",
    )

@router.post(
    "/",
    response_model=AppointmentResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[
        Depends(require_permission(PermissionKey.APPOINTMENTS_CREATE.value))
    ]
)
def create_appointment(
    appointment_data: AppointmentCreate,
    background_tasks: BackgroundTasks,
    service: Annotated[
        AppointmentService,
        Depends(get_appointment_service)
    ],
    realtime_service: Annotated[
        AppointmentRealtimeService,
        Depends(get_appointment_realtime_service),
    ],
    current_user: Annotated[
        User,
        Depends(get_current_user),
    ],
):

    try:
        appointment = service.create_appointment(
            appointment_data
        )

    except AppointmentRuleError as error:
        handle_appointment_error(error)

    if appointment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found"
        )

    realtime_service.publish_created(
        appointment_id=appointment.id,
        creator_user_id=current_user.id,
    )

    background_tasks.add_task(
        websocket_manager.broadcast,
        {
            "type": RealtimeEvent.APPOINTMENTS_CREATED.value,
            "entity": RealtimeEntity.APPOINTMENTS.value,
            "entity_id": appointment.id,
        }
    )

    return appointment


@router.get(
    "/",
    response_model=AppointmentListResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.APPOINTMENTS_VIEW.value))
    ]
)
def get_appointments(
    pagination: Annotated[dict, Depends(get_pagination)],
    service: Annotated[
        AppointmentService,
        Depends(get_appointment_service)
    ],
    appointment_date: date | None = Query(default=None),
    doctor_id: int | None = Query(default=None, gt=0),
):
    return service.get_appointments(
        page=pagination["page"],
        limit=pagination["limit"],
        appointment_date=appointment_date,
        doctor_id=doctor_id,
    )


@router.patch(
    "/{appointment_id}",
    response_model=AppointmentResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.APPOINTMENTS_EDIT.value))
    ]
)
def update_appointment(
    appointment_id: int,
    appointment_data: AppointmentUpdate,
    background_tasks: BackgroundTasks,
    service: Annotated[
        AppointmentService,
        Depends(get_appointment_service)
    ]
):

    try:
        appointment = service.update_appointment(
            appointment_id,
            appointment_data
        )

    except AppointmentRuleError as error:
        handle_appointment_error(error)

    if appointment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found"
        )

    background_tasks.add_task(
        websocket_manager.broadcast,
        {
            "type": RealtimeEvent.APPOINTMENTS_UPDATED.value,
            "entity": RealtimeEntity.APPOINTMENTS.value,
            "entity_id": appointment.id,
        }
    )

    return appointment

@router.get(
    "/patient/{patient_id}",
    response_model=list[AppointmentResponse],
    dependencies=[
        Depends(require_permission(PermissionKey.APPOINTMENTS_VIEW.value))
    ]
)
def get_patient_appointments(
    patient_id: int,
    pagination: Annotated[dict, Depends(get_pagination)],
    service: Annotated[
        AppointmentService,
        Depends(get_appointment_service)
    ]
):

    appointments = service.get_patient_appointments(
        patient_id,
        (pagination["page"] - 1) * pagination["limit"],
        pagination["limit"]
    )

    if appointments is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found"
        )

    return appointments


@router.get(
    "/{appointment_id}/details",
    response_model=AppointmentDetailsResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.APPOINTMENTS_VIEW.value))
    ]
)
def get_appointment_details(
    appointment_id: int,
    service: Annotated[
        AppointmentService,
        Depends(get_appointment_service)
    ]
):

    details = service.get_appointment_details(appointment_id)

    if details is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found"
        )

    return details


@router.get(
    "/{appointment_id}",
    response_model=AppointmentResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.APPOINTMENTS_VIEW.value))
    ]
)
def get_appointment(
    appointment_id: int,
    service: Annotated[
        AppointmentService,
        Depends(get_appointment_service)
    ]
):

    appointment = service.get_appointment(appointment_id)

    if appointment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found"
        )

    return appointment


@router.delete(
    "/{appointment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[
        Depends(require_permission(PermissionKey.APPOINTMENTS_DELETE.value))
    ]
)
def delete_appointment(
    appointment_id: int,
    background_tasks: BackgroundTasks,
    service: Annotated[
        AppointmentService,
        Depends(get_appointment_service)
    ]
):

    try:
        deleted = service.delete_appointment(appointment_id)
    except AppointmentDeletionConflictError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        )

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found"
        )

    background_tasks.add_task(
        websocket_manager.broadcast,
        {
            "type": RealtimeEvent.APPOINTMENTS_DELETED.value,
            "entity": RealtimeEntity.APPOINTMENTS.value,
            "entity_id": appointment_id,
        }
    )

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{appointment_id}/cancel",
    response_model=AppointmentResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.APPOINTMENTS_EDIT.value))
    ]
)
def cancel_appointment(
    appointment_id: int,
    background_tasks: BackgroundTasks,
    service: Annotated[
        AppointmentService,
        Depends(get_appointment_service)
    ]
):

    appointment = service.change_appointment_status(
        appointment_id,
        AppointmentStatus.CANCELLED
    )

    if appointment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found"
        )

    if appointment is False:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only scheduled appointments can be cancelled"
        )

    background_tasks.add_task(
        websocket_manager.broadcast,
        {
            "type": RealtimeEvent.APPOINTMENTS_UPDATED.value,
            "entity": RealtimeEntity.APPOINTMENTS.value,
            "entity_id": appointment.id,
        }
    )

    return appointment


@router.post(
    "/{appointment_id}/no-show",
    response_model=AppointmentResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.APPOINTMENTS_EDIT.value))
    ]
)
def mark_appointment_no_show(
    appointment_id: int,
    background_tasks: BackgroundTasks,
    service: Annotated[
        AppointmentService,
        Depends(get_appointment_service)
    ]
):

    appointment = service.change_appointment_status(
        appointment_id,
        AppointmentStatus.NO_SHOW
    )

    if appointment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found"
        )

    if appointment is False:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only scheduled appointments can be marked as no-show"
        )

    background_tasks.add_task(
        websocket_manager.broadcast,
        {
            "type": RealtimeEvent.APPOINTMENTS_UPDATED.value,
            "entity": RealtimeEntity.APPOINTMENTS.value,
            "entity_id": appointment.id,
        }
    )

    return appointment


@router.post(
    "/{appointment_id}/complete",
    response_model=AppointmentCompletionResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.APPOINTMENTS_EDIT.value)),
        Depends(require_permission(PermissionKey.VISITS_CREATE.value)),
    ]
)
def complete_appointment(
    appointment_id: int,
    data: AppointmentCompletionRequest,
    background_tasks: BackgroundTasks,
    service: Annotated[
        AppointmentCompletionService,
        Depends(get_appointment_completion_service)
    ],
    realtime_service: Annotated[
        AppointmentRealtimeService,
        Depends(get_appointment_realtime_service),
    ],
    current_user: Annotated[
        User,
        Depends(get_current_user),
    ],
):

    result = service.complete_appointment(
        appointment_id,
        data
    )

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found"
        )

    if result is False:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only scheduled appointments can be completed"
        )

    realtime_service.publish_visit_created(
        visit_id=result["visit"].id,
        creator_user_id=current_user.id,
    )

    background_tasks.add_task(
        websocket_manager.broadcast,
        {
            "type": RealtimeEvent.APPOINTMENTS_UPDATED.value,
            "entity": RealtimeEntity.APPOINTMENTS.value,
            "entity_id": appointment_id,
        }
    )
    background_tasks.add_task(
        websocket_manager.broadcast,
        {
            "type": RealtimeEvent.VISITS_CREATED.value,
            "entity": RealtimeEntity.VISITS.value,
            "entity_id": result["visit"].id,
        }
    )
    for prescription in result["prescriptions"]:
        background_tasks.add_task(
            websocket_manager.broadcast,
            {
                "type": RealtimeEvent.PRESCRIPTIONS_CREATED.value,
                "entity": RealtimeEntity.PRESCRIPTIONS.value,
                "entity_id": prescription.id,
            }
        )
    for lab_order in result["lab_orders"]:
        background_tasks.add_task(
            websocket_manager.broadcast,
            {
                "type": RealtimeEvent.LAB_ORDERS_CREATED.value,
                "entity": RealtimeEntity.LAB_ORDERS.value,
                "entity_id": lab_order.id,
            }
        )
    background_tasks.add_task(
        websocket_manager.broadcast,
        {
            "type": RealtimeEvent.BILLINGS_CREATED.value,
            "entity": RealtimeEntity.BILLINGS.value,
            "entity_id": result["billing"].id,
        }
    )

    return result