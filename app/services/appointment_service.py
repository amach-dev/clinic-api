from datetime import date, datetime, time
from sqlalchemy.exc import IntegrityError

from app.repositories.appointment_repository import AppointmentRepository
from app.repositories.patient_repository import PatientRepository
from app.repositories.setting_repository import SettingRepository

from app.schemas.appointment import (
    AppointmentCreate,
    AppointmentUpdate,
    AppointmentResponse,
    AppointmentListItem,
    AppointmentListResponse,
    AppointmentPatientInfo,
)

from app.enums import AppointmentStatus


# Business rule exceptions

class AppointmentRuleError(Exception):
    pass


class AppointmentInPastError(AppointmentRuleError):
    pass


class OutsideWorkingHoursError(AppointmentRuleError):
    pass


class AppointmentConflictError(AppointmentRuleError):
    pass


class AppointmentNotScheduledError(AppointmentRuleError):
    pass


class AppointmentDeletionConflictError(AppointmentRuleError):
    pass


class WorkingHoursConfigurationError(AppointmentRuleError):
    pass


class AppointmentService:

    def __init__(
        self,
        appointment_repository: AppointmentRepository,
        patient_repository: PatientRepository,
        setting_repository: SettingRepository,
    ):
        self.appointment_repository = appointment_repository
        self.patient_repository = patient_repository
        self.setting_repository = setting_repository

        # All repositories use the same database session
        self.db = appointment_repository.db

    def _get_working_hours(self) -> tuple[time, time]:

        settings = self.setting_repository.get_working_hours_for_update()

        try:
            working_start = time.fromisoformat(
                settings["working_start"].strip()
            )

            working_end = time.fromisoformat(
                settings["working_end"].strip()
            )

        except (KeyError, ValueError, AttributeError):
            raise WorkingHoursConfigurationError(
                "Clinic working hours are missing or invalid"
            )

        if (
            working_start.tzinfo is not None
            or working_end.tzinfo is not None
            or working_start >= working_end
        ):
            raise WorkingHoursConfigurationError(
                "Clinic working hours configuration is invalid"
            )

        return working_start, working_end

    @staticmethod
    def _validate_schedule(
        appointment_date: date,
        appointment_time: time,
        working_start: time,
        working_end: time,
    ) -> None:

        now = datetime.now()

        # Prevent appointments in the past
        if (
            appointment_date < now.date()
            or (
                appointment_date == now.date()
                and appointment_time <= now.time()
            )
        ):
            raise AppointmentInPastError(
                "Appointments cannot be scheduled in the past"
            )

        # Appointment start must be within clinic working hours
        if not working_start <= appointment_time < working_end:
            raise OutsideWorkingHoursError(
                "Appointment time is outside clinic working hours"
            )

    def _check_conflict(
        self,
        appointment_date: date,
        appointment_time: time,
        exclude_appointment_id: int | None = None,
    ) -> None:

        conflict = self.appointment_repository.has_scheduled_conflict(
            appointment_date=appointment_date,
            appointment_time=appointment_time,
            exclude_appointment_id=exclude_appointment_id,
        )

        if conflict:
            raise AppointmentConflictError(
                "Another appointment is already scheduled at this time"
            )

    # ---------------------------------------------------------
    # Create appointment
    # ---------------------------------------------------------

    def create_appointment(
        self,
        appointment_data: AppointmentCreate
    ):

        try:
            # Ensure patient exists
            patient = self.patient_repository.get_by_id(
                appointment_data.patient_id
            )

            if patient is None:
                self.db.rollback()
                return None

            # Lock working-hour settings before checking availability
            working_start, working_end = self._get_working_hours()

            self._validate_schedule(
                appointment_date=appointment_data.appointment_date,
                appointment_time=appointment_data.appointment_time,
                working_start=working_start,
                working_end=working_end,
            )

            self._check_conflict(
                appointment_date=appointment_data.appointment_date,
                appointment_time=appointment_data.appointment_time,
            )

            appointment = self.appointment_repository.create(
                appointment_data
            )

            self.db.commit()
            self.db.refresh(appointment)

            return appointment

        except Exception:
            self.db.rollback()
            raise

    # ---------------------------------------------------------
    # Read operations
    # ---------------------------------------------------------

    def get_appointment(self, appointment_id: int):
        return self.appointment_repository.get_by_id(
            appointment_id
        )

    def get_appointment_details(self, appointment_id: int):
        appointment = self.appointment_repository.get_details_by_id(
            appointment_id
        )

        if appointment is None:
            return None

        visit = appointment.visit

        return {
            "appointment": appointment,
            "patient": appointment.patient,
            "visit": visit,
            "prescriptions": visit.prescriptions if visit else [],
            "lab_orders": visit.lab_orders if visit else [],
            "billing": visit.billing if visit else None,
        }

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

    def get_appointments(
        self,
        page: int,
        limit: int,
        appointment_date: date | None = None,
    ) -> AppointmentListResponse:

        rows, total_count = self.appointment_repository.get_all(
            page=page,
            limit=limit,
            appointment_date=appointment_date,
        )

        items = []

        for appointment, first_name, last_name in rows:

            appointment_data = AppointmentResponse.model_validate(
                appointment
            ).model_dump()

            items.append(
                AppointmentListItem(
                    **appointment_data,
                    patient=AppointmentPatientInfo(
                        first_name=first_name,
                        last_name=last_name,
                    )
                )
            )

        return AppointmentListResponse(
            items=items,
            total_count=total_count,
            page=page,
            limit=limit,
        )

    # ---------------------------------------------------------
    # Update appointment
    # ---------------------------------------------------------

    def update_appointment(
        self,
        appointment_id: int,
        appointment_data: AppointmentUpdate,
    ):

        update_data = appointment_data.model_dump(
            exclude_unset=True
        )

        schedule_fields = {
            "appointment_date",
            "appointment_time",
        }

        schedule_changed = bool(
            schedule_fields.intersection(update_data)
        )

        try:
            # Acquire settings locks first when schedule changes.
            # This keeps the same lock order as appointment creation.
            if schedule_changed:
                working_start, working_end = self._get_working_hours()

            # Lock the appointment before updating it
            appointment = self.appointment_repository.get_by_id_for_update(
                appointment_id
            )

            if appointment is None:
                self.db.rollback()
                return None

            if appointment.status != AppointmentStatus.SCHEDULED:
                raise AppointmentNotScheduledError(
                    "Only scheduled appointments can be edited"
                )

            if schedule_changed:

                # Use existing values for fields not included in PATCH
                new_date = update_data.get(
                    "appointment_date",
                    appointment.appointment_date,
                )

                new_time = update_data.get(
                    "appointment_time",
                    appointment.appointment_time,
                )

                self._validate_schedule(
                    appointment_date=new_date,
                    appointment_time=new_time,
                    working_start=working_start,
                    working_end=working_end,
                )

                self._check_conflict(
                    appointment_date=new_date,
                    appointment_time=new_time,
                    exclude_appointment_id=appointment_id,
                )

            updated_appointment = (
                self.appointment_repository.update_fields(
                    appointment,
                    update_data,
                )
            )

            self.db.commit()
            self.db.refresh(updated_appointment)

            return updated_appointment

        except Exception:
            self.db.rollback()
            raise

    # ---------------------------------------------------------
    # Change appointment status
    # ---------------------------------------------------------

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

    def delete_appointment(self, appointment_id: int) -> bool | None:

        try:
            appointment = self.appointment_repository.get_by_id_for_update(
                appointment_id
            )

            if appointment is None:
                self.db.rollback()
                return None

            if appointment.status == AppointmentStatus.COMPLETED:
                raise AppointmentDeletionConflictError(
                    "Completed appointments cannot be deleted"
                )

            if self.appointment_repository.has_visit(appointment_id):
                raise AppointmentDeletionConflictError(
                    "Appointments linked to a visit cannot be deleted"
                )

            deleted = self.appointment_repository.delete_by_id(
                appointment_id
            )

            self.db.commit()

            return deleted

        except AppointmentDeletionConflictError:
            self.db.rollback()
            raise

        except IntegrityError as error:
            self.db.rollback()
            raise AppointmentDeletionConflictError(
                "The appointment is referenced by another record"
            ) from error

        except Exception:
            self.db.rollback()
            raise