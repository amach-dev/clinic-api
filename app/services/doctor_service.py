from datetime import date
from sqlalchemy.exc import IntegrityError

from app.repositories.doctor_repository import DoctorRepository
from app.repositories.user_repository import UserRepository

from app.schemas.doctor import (
    DoctorCreate,
    DoctorUpdate,
    DoctorResponse,
    DoctorProfileResponse,
)

from app.models.doctor import Doctor


# Business rule exceptions

class DoctorRuleError(Exception):
    pass


class DoctorNotFoundError(DoctorRuleError):
    pass


class DoctorUserNotFoundError(DoctorRuleError):
    pass


class DoctorUserInactiveError(DoctorRuleError):
    pass


class DoctorUserRoleError(DoctorRuleError):
    pass


class DoctorUserAlreadyLinkedError(DoctorRuleError):
    pass


class DoctorConflictError(DoctorRuleError):
    pass


class DoctorHasUpcomingAppointmentsError(DoctorRuleError):
    pass


class DoctorService:

    def __init__(
        self,
        doctor_repository: DoctorRepository,
        user_repository: UserRepository,
    ):
        self.doctor_repository = doctor_repository
        self.user_repository = user_repository

        # All repositories use the same database session
        self.db = doctor_repository.db

    @staticmethod
    def _build_doctor_response(
        doctor: Doctor,
        is_on_leave: bool,
    ) -> DoctorResponse:
        return DoctorResponse(
            id=doctor.id,
            user_id=doctor.user_id,
            full_name=doctor.full_name,
            specialization=doctor.specialization,
            license_number=doctor.license_number,
            phone=doctor.phone,
            is_active=doctor.is_active,
            is_on_leave=is_on_leave,
            created_at=doctor.created_at,
            updated_at=doctor.updated_at,
        )

    def _get_doctor_response(self, doctor_id: int) -> DoctorResponse:
        result = self.doctor_repository.get_by_id_with_leave(doctor_id)

        if result is None:
            raise RuntimeError("Doctor could not be loaded after update")

        return self._build_doctor_response(*result)

    # ---------------------------------------------------------
    # Validate user account link
    # ---------------------------------------------------------

    def _validate_user_link(
        self,
        user_id: int,
        exclude_doctor_id: int | None = None,
    ) -> None:

        user = self.user_repository.get_by_id_for_update(user_id)

        if user is None:
            raise DoctorUserNotFoundError(
                "User account not found"
            )

        if not user.is_active:
            raise DoctorUserInactiveError(
                "Cannot link an inactive user account"
            )

        if user.role.name != "Doctor":
            raise DoctorUserRoleError(
                "Only accounts with the Doctor role can be linked"
            )

        linked_doctor = self.doctor_repository.get_by_user_id(
            user_id
        )

        if (
            linked_doctor is not None
            and linked_doctor.id != exclude_doctor_id
        ):
            raise DoctorUserAlreadyLinkedError(
                "This user account is already linked to another doctor"
            )

    # ---------------------------------------------------------
    # Create doctor
    # ---------------------------------------------------------

    def create_doctor(
        self,
        doctor_data: DoctorCreate,
    ) -> DoctorResponse:

        try:
            data = doctor_data.model_dump()

            doctor = self.doctor_repository.create(data)

            self.db.commit()
            self.db.refresh(doctor)

            return self._get_doctor_response(doctor.id)

        except IntegrityError as error:
            self.db.rollback()

            raise DoctorConflictError(
                "Doctor data conflicts with an existing record"
            ) from error

        except Exception:
            self.db.rollback()
            raise

    # ---------------------------------------------------------
    # Read operations
    # ---------------------------------------------------------

    def get_doctor(
        self,
        doctor_id: int
    ) -> DoctorResponse | None:

        result = self.doctor_repository.get_by_id_with_leave(
            doctor_id
        )

        if result is None:
            return None

        doctor, is_on_leave = result

        return self._build_doctor_response(doctor, is_on_leave)

    def get_doctor_profile(
        self,
        doctor_id: int,
    ) -> DoctorProfileResponse | None:
        profile = self.doctor_repository.get_profile(doctor_id)

        if profile is None:
            return None

        doctor, is_on_leave = profile["doctor"]

        return DoctorProfileResponse(
            doctor=self._build_doctor_response(doctor, is_on_leave),
            statistics=profile["statistics"],
            visits=profile["visits"],
            billings=profile["billings"],
        )

    def get_doctor_by_user(
        self,
        user_id: int
    ) -> Doctor | None:

        return self.doctor_repository.get_by_user_id(
            user_id
        )

    def get_doctors(
        self,
        page: int,
        limit: int,
        search: str | None = None,
        specialization: str | None = None,
        is_active: bool | None = None,
    ):

        rows, total_count = self.doctor_repository.get_all(
            page=page,
            limit=limit,
            search=search,
            specialization=specialization,
            is_active=is_active,
        )

        return {
            "items": [
                self._build_doctor_response(doctor, is_on_leave)
                for doctor, is_on_leave in rows
            ],
            "total_count": total_count,
            "page": page,
            "limit": limit,
        }

    def get_doctor_options(
        self,
        search: str | None = None,
        specialization: str | None = None,
        limit: int = 50,
        appointment_date: date | None = None,
    ) -> list[dict]:

        return self.doctor_repository.get_options(
            search=search,
            specialization=specialization,
            limit=limit,
            appointment_date=appointment_date,
        )

    # ---------------------------------------------------------
    # Update doctor
    # ---------------------------------------------------------

    def update_doctor(
        self,
        doctor_id: int,
        doctor_data: DoctorUpdate,
    ) -> DoctorResponse | None:

        update_data = doctor_data.model_dump(
            exclude_unset=True
        )

        try:
            doctor = self.doctor_repository.get_by_id_for_update(
                doctor_id
            )

            if doctor is None:
                self.db.rollback()
                return None

            updated_doctor = self.doctor_repository.update_fields(
                doctor,
                update_data,
            )

            self.db.commit()
            self.db.refresh(updated_doctor)

            return self._get_doctor_response(updated_doctor.id)

        except IntegrityError as error:
            self.db.rollback()

            raise DoctorConflictError(
                "Doctor data conflicts with an existing record"
            ) from error

        except Exception:
            self.db.rollback()
            raise

    def set_doctor_user(
        self,
        doctor_id: int,
        user_id: int | None,
    ) -> DoctorResponse | None:

        try:
            doctor = self.doctor_repository.get_by_id_for_update(
                doctor_id
            )

            if doctor is None:
                self.db.rollback()
                return None

            if user_id is not None:
                self._validate_user_link(
                    user_id,
                    exclude_doctor_id=doctor_id,
                )

            updated_doctor = self.doctor_repository.update_fields(
                doctor,
                {"user_id": user_id},
            )

            self.db.commit()
            self.db.refresh(updated_doctor)

            return self._get_doctor_response(updated_doctor.id)

        except IntegrityError as error:
            self.db.rollback()

            raise DoctorConflictError(
                "Doctor data conflicts with an existing record"
            ) from error

        except Exception:
            self.db.rollback()
            raise

    # ---------------------------------------------------------
    # Activate / Deactivate doctor
    # ---------------------------------------------------------

    def set_doctor_active(
        self,
        doctor_id: int,
        is_active: bool,
    ) -> DoctorResponse | None:

        try:
            doctor = self.doctor_repository.get_by_id_for_update(
                doctor_id
            )

            if doctor is None:
                self.db.rollback()
                return None

            if not is_active:

                has_upcoming = (
                    self.doctor_repository
                    .has_upcoming_scheduled_appointments(
                        doctor_id
                    )
                )

                if has_upcoming:
                    raise DoctorHasUpcomingAppointmentsError(
                        "Doctor has upcoming scheduled appointments. "
                        "Reassign or cancel them before deactivation."
                    )

            self.doctor_repository.update_fields(
                doctor,
                {"is_active": is_active},
            )

            self.db.commit()
            self.db.refresh(doctor)

            return self._get_doctor_response(doctor.id)

        except Exception:
            self.db.rollback()
            raise