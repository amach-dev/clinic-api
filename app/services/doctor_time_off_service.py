from datetime import date

from sqlalchemy.exc import IntegrityError

from app.repositories.doctor_repository import DoctorRepository

from app.repositories.doctor_time_off_repository import (
    DoctorTimeOffRepository
)

from app.schemas.doctor_time_off import (
    DoctorTimeOffCreate,
    DoctorTimeOffUpdate,
    DoctorTimeOffDoctorInfo,
    DoctorTimeOffListResponse,
    DoctorTimeOffWithDoctorResponse,
)


# Business rule exceptions

class DoctorTimeOffRuleError(Exception):
    pass


class DoctorTimeOffDoctorNotFoundError(
    DoctorTimeOffRuleError
):
    pass


class DoctorTimeOffOverlapError(
    DoctorTimeOffRuleError
):
    pass


class DoctorTimeOffAppointmentConflictError(
    DoctorTimeOffRuleError
):
    pass


class DoctorTimeOffInvalidPeriodError(DoctorTimeOffRuleError):
    pass


class DoctorTimeOffService:

    def __init__(
        self,
        doctor_repository: DoctorRepository,
        time_off_repository: DoctorTimeOffRepository,
    ):

        self.doctor_repository = doctor_repository
        self.time_off_repository = time_off_repository

        # All repositories use the same database session
        self.db = doctor_repository.db

    # ---------------------------------------------------------
    # Validate doctor time off
    # ---------------------------------------------------------

    def _validate_time_off(
        self,
        doctor_id: int,
        start_at: date,
        end_at: date,
        exclude_time_off_id: int | None = None,
    ) -> None:

        if start_at > end_at:
            raise DoctorTimeOffInvalidPeriodError(
                "End date must be on or after start date"
            )

        # Prevent overlapping time-off periods
        has_overlap = self.time_off_repository.has_overlap(
            doctor_id=doctor_id,
            start_at=start_at,
            end_at=end_at,
            exclude_id=exclude_time_off_id,
        )

        if has_overlap:
            raise DoctorTimeOffOverlapError(
                "This time-off period overlaps with another time-off period"
            )

        # Prevent time off from conflicting with scheduled appointments
        appointments = (
            self.time_off_repository
            .get_scheduled_appointments_in_period(
                doctor_id=doctor_id,
                start_at=start_at,
                end_at=end_at,
            )
        )

        if appointments:
            raise DoctorTimeOffAppointmentConflictError(
                "This time-off period contains scheduled appointments. "
                "Reassign or cancel those appointments first."
            )

    # ---------------------------------------------------------
    # Create time off
    # ---------------------------------------------------------

    def create_time_off(
        self,
        doctor_id: int,
        time_off_data: DoctorTimeOffCreate,
    ):

        try:
            # Lock doctor first.
            # Appointment creation and schedule changes use the same lock.
            doctor = self.doctor_repository.get_by_id_for_update(
                doctor_id
            )

            if doctor is None:
                self.db.rollback()
                return None

            data = time_off_data.model_dump()

            self._validate_time_off(
                doctor_id=doctor_id,
                start_at=data["start_at"],
                end_at=data["end_at"],
            )

            time_off = self.time_off_repository.create({
                "doctor_id": doctor_id,
                **data,
            })

            self.db.commit()
            self.db.refresh(time_off)

            return time_off

        except IntegrityError:
            self.db.rollback()
            raise

        except Exception:
            self.db.rollback()
            raise

    # ---------------------------------------------------------
    # Read operations
    # ---------------------------------------------------------

    def get_time_off(
        self,
        time_off_id: int
    ):

        return self.time_off_repository.get_by_id(
            time_off_id
        )

    def get_all_time_offs(
        self,
        page: int,
        limit: int,
        search: str | None = None,
    ) -> DoctorTimeOffListResponse:
        rows, total_count = self.time_off_repository.get_all(
            page=page,
            limit=limit,
            search=search,
        )

        return DoctorTimeOffListResponse(
            items=[
                DoctorTimeOffWithDoctorResponse(
                    id=time_off.id,
                    doctor_id=time_off.doctor_id,
                    start_at=time_off.start_at,
                    end_at=time_off.end_at,
                    reason=time_off.reason,
                    created_at=time_off.created_at,
                    doctor=DoctorTimeOffDoctorInfo(
                        id=doctor.id,
                        full_name=doctor.full_name,
                        specialization=doctor.specialization,
                        phone=doctor.phone,
                        license_number=doctor.license_number,
                    ),
                )
                for time_off, doctor in rows
            ],
            total_count=total_count,
            page=page,
            limit=limit,
        )

    def get_doctor_time_offs(
        self,
        doctor_id: int,
        start_from: date | None = None,
        end_before: date | None = None,
    ):

        doctor = self.doctor_repository.get_by_id(
            doctor_id
        )

        if doctor is None:
            return None

        return self.time_off_repository.get_by_doctor(
            doctor_id=doctor_id,
            start_from=start_from,
            end_before=end_before,
        )

    # ---------------------------------------------------------
    # Update time off
    # ---------------------------------------------------------

    def update_time_off(
        self,
        doctor_id: int,
        time_off_id: int,
        time_off_data: DoctorTimeOffUpdate,
    ):

        update_data = time_off_data.model_dump(
            exclude_unset=True
        )

        try:
            existing = self.time_off_repository.get_by_id(
                time_off_id
            )

            if (
                existing is None
                or existing.doctor_id != doctor_id
            ):
                self.db.rollback()
                return None

            doctor = self.doctor_repository.get_by_id_for_update(
                doctor_id
            )

            if doctor is None:
                self.db.rollback()
                return None

            time_off = (
                self.time_off_repository.get_by_id_for_update(
                    time_off_id
                )
            )

            if (
                time_off is None
                or time_off.doctor_id != doctor_id
            ):
                self.db.rollback()
                return None

            period_changed = bool(
                {"start_at", "end_at"}.intersection(update_data)
            )

            if period_changed:

                new_start = update_data.get(
                    "start_at",
                    time_off.start_at,
                )

                new_end = update_data.get(
                    "end_at",
                    time_off.end_at,
                )

                self._validate_time_off(
                    doctor_id=doctor_id,
                    start_at=new_start,
                    end_at=new_end,
                    exclude_time_off_id=time_off_id,
                )

            updated = self.time_off_repository.update_fields(
                time_off,
                update_data,
            )

            self.db.commit()
            self.db.refresh(updated)

            return updated

        except Exception:
            self.db.rollback()
            raise

    # ---------------------------------------------------------
    # Delete time off
    # ---------------------------------------------------------

    def delete_time_off(
        self,
        doctor_id: int,
        time_off_id: int,
    ) -> bool | None:

        try:
            existing = self.time_off_repository.get_by_id(
                time_off_id
            )

            if (
                existing is None
                or existing.doctor_id != doctor_id
            ):
                self.db.rollback()
                return None

            doctor = self.doctor_repository.get_by_id_for_update(
                doctor_id
            )

            if doctor is None:
                self.db.rollback()
                return None

            time_off = (
                self.time_off_repository.get_by_id_for_update(
                    time_off_id
                )
            )

            if (
                time_off is None
                or time_off.doctor_id != doctor_id
            ):
                self.db.rollback()
                return None

            deleted = self.time_off_repository.delete_by_id(
                time_off_id
            )

            self.db.commit()

            return deleted

        except Exception:
            self.db.rollback()
            raise