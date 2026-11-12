from app.repositories.appointment_repository import AppointmentRepository
from app.repositories.patient_repository import PatientRepository
from app.schemas.appointment import AppointmentCreate

from app.enums import AppointmentStatus

class AppointmentService:

    def __init__(
        self,
        appointment_repository: AppointmentRepository,
        patient_repository: PatientRepository
    ):
        self.appointment_repository = appointment_repository
        self.patient_repository = patient_repository

    def create_appointment(
        self,
        appointment_data: AppointmentCreate
    ):
        # Ensure patient exists
        patient = self.patient_repository.get_by_id(
            appointment_data.patient_id
        )

        if patient is None:
            return None

        return self.appointment_repository.create(
            appointment_data
        )

    def get_appointment(self, appointment_id: int):
        return self.appointment_repository.get_by_id(
            appointment_id
        )

    def get_patient_appointments(
        self,
        patient_id: int,
        skip: int,
        limit: int
    ):
        patient = self.patient_repository.get_by_id(patient_id)

        if patient is None:
            return None

        return self.appointment_repository.get_by_patient(
            patient_id,
            skip,
            limit
        )

    def get_appointments(self, skip: int, limit: int):
        return self.appointment_repository.get_all(
            skip,
            limit
        )


    def change_appointment_status(
        self,
        appointment_id: int,
        new_status: AppointmentStatus
    ):

        appointment = self.appointment_repository.get_by_id(
            appointment_id
        )

        if appointment is None:
            return None

        if appointment.status != AppointmentStatus.SCHEDULED:
            return False

        updated = self.appointment_repository.change_status_if_scheduled(
            appointment_id,
            new_status
        )

        if not updated:
            return False

        return self.appointment_repository.get_by_id(appointment_id)