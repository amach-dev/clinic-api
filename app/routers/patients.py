from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Response,
    status,
    Query,
)

from app.core.websocket_manager import websocket_manager
from app.enums import PermissionKey, RealtimeEntity, RealtimeEvent
from app.schemas.patient import (
    PatientCreate,
    PatientResponse,
    PatientUpdate,
    PatientListResponse,
    PatientOptionResponse,
    PatientProfileResponse,
)
from app.services.patient_service import PatientService
from app.dependencies import (
    get_patient_service,
    get_pagination,
    require_permission,
)


router = APIRouter(
    prefix="/patients",
    tags=["Patients"]
)


@router.post(
    "/",
    response_model=PatientResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission(PermissionKey.PATIENTS_CREATE.value))]
)
def create_patient(
    patient_data: PatientCreate,
    background_tasks: BackgroundTasks,
    service: Annotated[
        PatientService,
        Depends(get_patient_service)
    ],
):
    patient = service.create_patient(patient_data)

    background_tasks.add_task(
        websocket_manager.broadcast,
        {
            "type": RealtimeEvent.PATIENTS_CREATED.value,
            "entity": RealtimeEntity.PATIENTS.value,
            "entity_id": patient.id,
        }
    )

    return patient

@router.get(
    "/",
    response_model=PatientListResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.PATIENTS_VIEW.value))
    ]
)
def get_patients(
    pagination: Annotated[dict, Depends(get_pagination)],
    service: Annotated[
        PatientService,
        Depends(get_patient_service)
    ],
    search: str | None = Query(default=None, max_length=100),
):
    return service.get_patients(
        page=pagination["page"],
        limit=pagination["limit"],
        search=search,
    )


@router.get(
    "/options",
    response_model=list[PatientOptionResponse],
    dependencies=[
        Depends(require_permission(PermissionKey.PATIENTS_VIEW.value))
    ]
)
def get_patient_options(
    service: Annotated[
        PatientService,
        Depends(get_patient_service)
    ],
    search: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=50, ge=1, le=100),
):
    return service.get_patient_options(
        search=search,
        limit=limit,
    )


@router.get(
    "/{patient_id}/profile",
    response_model=PatientProfileResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.PATIENTS_VIEW.value))
    ]
)
def get_patient_profile(
    patient_id: int,
    service: Annotated[
        PatientService,
        Depends(get_patient_service)
    ],
):
    profile = service.get_patient_profile(patient_id)

    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found"
        )

    return profile

@router.get(
    "/{patient_id}",
    response_model=PatientResponse,
    dependencies=[Depends(require_permission(PermissionKey.PATIENTS_VIEW.value))]
)
def get_patient(
    patient_id: int,
    service: Annotated[PatientService, Depends(get_patient_service)]
):

    patient = service.get_patient(patient_id)

    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found"
        )

    return patient


@router.patch(
    "/{patient_id}",
    response_model=PatientResponse,
    dependencies=[Depends(require_permission(PermissionKey.PATIENTS_EDIT.value))]
)
def update_patient(
    patient_id: int,
    patient_data: PatientUpdate,
    background_tasks: BackgroundTasks,
    service: Annotated[
        PatientService,
        Depends(get_patient_service)
    ]
):

    patient = service.update_patient(
        patient_id,
        patient_data
    )

    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found"
        )

    background_tasks.add_task(
        websocket_manager.broadcast,
        {
            "type": RealtimeEvent.PATIENTS_UPDATED.value,
            "entity": RealtimeEntity.PATIENTS.value,
            "entity_id": patient.id,
        }
    )

    return patient


@router.delete(
    "/{patient_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission(PermissionKey.PATIENTS_DELETE.value))]
)
def delete_patient(
    patient_id: int,
    background_tasks: BackgroundTasks,
    service: Annotated[
        PatientService,
        Depends(get_patient_service)
    ]
):

    deleted = service.delete_patient(patient_id)

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found"
        )

    background_tasks.add_task(
        websocket_manager.broadcast,
        {
            "type": RealtimeEvent.PATIENTS_DELETED.value,
            "entity": RealtimeEntity.PATIENTS.value,
            "entity_id": patient_id,
        }
    )

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )



