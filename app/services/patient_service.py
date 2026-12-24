from sqlalchemy.exc import IntegrityError

from app.repositories.patient_repository import PatientRepository

from app.schemas.patient import (
    PatientCreate,
    PatientUpdate,
    PatientResponse,
    PatientListItem,
    PatientListResponse,
)


class PatientDeletionConflictError(Exception):
    """Raised when related records prevent deleting a patient."""


class PatientService:

    def __init__(self, repository: PatientRepository):
        self.repository = repository

    def create_patient(self, patient_data: PatientCreate):
        return self.repository.create(patient_data)

    def get_patient(self, patient_id: int):
        return self.repository.get_by_id(patient_id)

    def get_patients(
        self,
        page: int,
        limit: int,
        search: str | None = None,
        include_balance: bool = False,
    ) -> PatientListResponse:

        patients, total_count = self.repository.get_all(
            page=page,
            limit=limit,
            search=search,
            include_balance=include_balance,
        )

        items = []

        for patient, balance in patients:

            patient_data = PatientResponse.model_validate(
                patient
            ).model_dump()

            patient_data["balance"] = balance

            items.append(
                PatientListItem.model_validate(patient_data)
            )

        return PatientListResponse(
            items=items,
            total_count=total_count,
            page=page,
            limit=limit,
        )

    def update_patient(
        self,
        patient_id: int,
        patient_data: PatientUpdate
    ):
        return self.repository.update(
            patient_id,
            patient_data
        )

    def delete_patient(self, patient_id: int):
        try:
            return self.repository.delete(patient_id)
        except IntegrityError as exc:
            # Foreign-key restrictions preserve appointments and medical history.
            raise PatientDeletionConflictError(
                "Patient has related records and cannot be deleted"
            ) from exc

    def get_patient_options(
        self,
        search: str | None = None,
        limit: int = 50,
    ):
        return self.repository.get_options(
            search=search,
            limit=limit,
        )

    def get_patient_profile(
        self,
        patient_id: int,
        *,
        include_appointments: bool = True,
        include_billing: bool = True,
    ):
        return self.repository.get_profile(
            patient_id,
            include_appointments=include_appointments,
            include_billing=include_billing,
        )