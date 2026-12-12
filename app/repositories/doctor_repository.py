from datetime import datetime

from sqlalchemy import select, func, or_, and_, exists
from sqlalchemy.orm import Session

from app.models.doctor import Doctor
from app.models.doctor_time_off import DoctorTimeOff
from app.models.appointment import Appointment
from app.enums import AppointmentStatus


class DoctorRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, doctor_data: dict) -> Doctor:

        doctor = Doctor(**doctor_data)

        self.db.add(doctor)
        self.db.flush()

        return doctor

    def get_by_id(self, doctor_id: int) -> Doctor | None:

        return self.db.get(Doctor, doctor_id)

    @staticmethod
    def _is_on_leave_expression():
        now = datetime.now()

        return exists().where(
            DoctorTimeOff.doctor_id == Doctor.id,
            DoctorTimeOff.start_at <= now.date(),
            DoctorTimeOff.end_at > now.date(),
        )

    def get_by_id_with_leave(
        self,
        doctor_id: int,
    ) -> tuple[Doctor, bool] | None:

        statement = (
            select(
                Doctor,
                self._is_on_leave_expression().label("is_on_leave"),
            )
            .where(Doctor.id == doctor_id)
        )

        row = self.db.execute(statement).one_or_none()

        if row is None:
            return None

        return row[0], row[1]

    def get_by_id_for_update(
        self,
        doctor_id: int
    ) -> Doctor | None:

        statement = (
            select(Doctor)
            .where(Doctor.id == doctor_id)
            .with_for_update()
        )

        return self.db.scalar(statement)

    def get_by_user_id(self, user_id: int) -> Doctor | None:

        statement = select(Doctor).where(
            Doctor.user_id == user_id
        )

        return self.db.scalar(statement)

    def get_all(
        self,
        page: int,
        limit: int,
        search: str | None = None,
        specialization: str | None = None,
        is_active: bool | None = None,
    ) -> tuple[list[tuple[Doctor, bool]], int]:

        filters = []

        if search and search.strip():

            search_term = f"%{search.strip()}%"

            filters.append(
                or_(
                    Doctor.full_name.ilike(search_term),
                    Doctor.specialization.ilike(search_term),
                    Doctor.phone.ilike(search_term),
                )
            )

        if specialization:
            filters.append(
                Doctor.specialization == specialization
            )

        if is_active is not None:
            filters.append(
                Doctor.is_active == is_active
            )

        count_statement = (
            select(func.count(Doctor.id))
            .where(*filters)
        )

        total_count = self.db.scalar(count_statement) or 0

        statement = (
            select(
                Doctor,
                self._is_on_leave_expression().label("is_on_leave"),
            )
            .where(*filters)
            .order_by(
                Doctor.full_name.asc(),
                Doctor.id.asc(),
            )
            .offset((page - 1) * limit)
            .limit(limit)
        )

        rows = list(self.db.execute(statement).all())

        return [(row[0], row[1]) for row in rows], total_count

    def get_options(
        self,
        search: str | None = None,
        specialization: str | None = None,
        limit: int = 50,
    ) -> list[dict]:

        is_on_leave = self._is_on_leave_expression()

        statement = select(
            Doctor.id,
            Doctor.full_name,
            Doctor.specialization,
            is_on_leave.label("is_on_leave"),
        ).where(
            Doctor.is_active.is_(True),
            ~is_on_leave,
        )

        if search and search.strip():

            search_term = f"%{search.strip()}%"

            statement = statement.where(
                or_(
                    Doctor.full_name.ilike(search_term),
                    Doctor.specialization.ilike(search_term),
                )
            )

        if specialization:
            statement = statement.where(
                Doctor.specialization == specialization
            )

        statement = (
            statement
            .order_by(
                Doctor.full_name.asc(),
                Doctor.id.asc(),
            )
            .limit(limit)
        )

        return [
            dict(row)
            for row in self.db.execute(statement).mappings().all()
        ]

    def update_fields(
        self,
        doctor: Doctor,
        update_data: dict,
    ) -> Doctor:

        for field, value in update_data.items():
            setattr(doctor, field, value)

        self.db.flush()

        return doctor

    def has_appointments(self, doctor_id: int) -> bool:

        statement = (
            select(Appointment.id)
            .where(Appointment.doctor_id == doctor_id)
            .limit(1)
        )

        return self.db.scalar(statement) is not None

    def deactivate(self, doctor: Doctor) -> Doctor:

        doctor.is_active = False

        self.db.flush()

        return doctor
    
    def has_upcoming_scheduled_appointments(
        self,
        doctor_id: int
    ) -> bool:

        now = datetime.now()

        statement = (
            select(Appointment.id)
            .where(
                Appointment.doctor_id == doctor_id,
                Appointment.status == AppointmentStatus.SCHEDULED,
                or_(
                    Appointment.appointment_date > now.date(),
                    and_(
                        Appointment.appointment_date == now.date(),
                        Appointment.appointment_time >= (
                            now.time().replace(microsecond=0)
                        )
                    )
                )
            )
            .limit(1)
        )

        return self.db.scalar(statement) is not None