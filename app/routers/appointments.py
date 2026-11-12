from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.schemas.appointment import (
    AppointmentCreate,
    AppointmentResponse
)

from app.enums import AppointmentStatus
from app.services.appointment_service import AppointmentService

from app.dependencies import (
    get_appointment_service,
    get_appointment_completion_service,
    get_pagination,
    require_permission,
)

from app.schemas.appointment_completion import (
    AppointmentCompletionRequest,
    AppointmentCompletionResponse
)

from app.services.appointment_completion_service import (
    AppointmentCompletionService
)


router = APIRouter(
    prefix="/appointments",
    tags=["Appointments"]
)


@router.post(
    "/",
    response_model=AppointmentResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[
        Depends(require_permission("appointments.create"))
    ]
)
def create_appointment(
    appointment_data: AppointmentCreate,
    service: Annotated[
        AppointmentService,
        Depends(get_appointment_service)
    ]
):

    appointment = service.create_appointment(appointment_data)

    if appointment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found"
        )

    return appointment


@router.get(
    "/",
    response_model=list[AppointmentResponse],
    dependencies=[
        Depends(require_permission("appointments.view"))
    ]
)
def get_appointments(
    pagination: Annotated[dict, Depends(get_pagination)],
    service: Annotated[
        AppointmentService,
        Depends(get_appointment_service)
    ]
):

    return service.get_appointments(
        pagination["skip"],
        pagination["limit"]
    )


@router.get(
    "/patient/{patient_id}",
    response_model=list[AppointmentResponse],
    dependencies=[
        Depends(require_permission("appointments.view"))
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
        pagination["skip"],
        pagination["limit"]
    )

    if appointments is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found"
        )

    return appointments


@router.get(
    "/{appointment_id}",
    response_model=AppointmentResponse,
    dependencies=[
        Depends(require_permission("appointments.view"))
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


@router.post(
    "/{appointment_id}/cancel",
    response_model=AppointmentResponse,
    dependencies=[
        Depends(require_permission("appointments.edit"))
    ]
)
def cancel_appointment(
    appointment_id: int,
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

    return appointment


@router.post(
    "/{appointment_id}/no-show",
    response_model=AppointmentResponse,
    dependencies=[
        Depends(require_permission("appointments.edit"))
    ]
)
def mark_appointment_no_show(
    appointment_id: int,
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

    return appointment


@router.post(
    "/{appointment_id}/complete",
    response_model=AppointmentCompletionResponse,
    dependencies=[
        Depends(require_permission("appointments.edit")),
        Depends(require_permission("visits.create")),
    ]
)
def complete_appointment(
    appointment_id: int,
    data: AppointmentCompletionRequest,
    service: Annotated[
        AppointmentCompletionService,
        Depends(get_appointment_completion_service)
    ]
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

    return result