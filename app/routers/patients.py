from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Response,
    status,
    Query,
)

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
    dependencies=[Depends(require_permission("patients.create"))]
)
def create_patient(
    patient_data: PatientCreate,
    service: Annotated[PatientService, Depends(get_patient_service)]
):
    return service.create_patient(patient_data)


@router.get(
    "/",
    response_model=PatientListResponse,
    dependencies=[
        Depends(require_permission("patients.view"))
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
        Depends(require_permission("patients.view"))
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
        Depends(require_permission("patients.view"))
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
    dependencies=[Depends(require_permission("patients.view"))]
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
    dependencies=[Depends(require_permission("patients.edit"))]
)
def update_patient(
    patient_id: int,
    patient_data: PatientUpdate,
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

    return patient


@router.delete(
    "/{patient_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission("patients.delete"))]
)
def delete_patient(
    patient_id: int,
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

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )



