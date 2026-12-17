from datetime import date

from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.orm import Session

from app.models.doctor import Doctor
from app.models.doctor_time_off import DoctorTimeOff
from app.models.appointment import Appointment
from app.enums import AppointmentStatus


class DoctorTimeOffRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, time_off_data: dict) -> DoctorTimeOff:

        time_off = DoctorTimeOff(**time_off_data)

        self.db.add(time_off)
        self.db.flush()

        return time_off

    def get_by_id(
        self,
        time_off_id: int
    ) -> DoctorTimeOff | None:

        return self.db.get(DoctorTimeOff, time_off_id)

    def get_all(
        self,
        page: int,
        limit: int,
        search: str | None = None,
    ) -> tuple[list[tuple[DoctorTimeOff, Doctor]], int]:
        filters = []

        if search and search.strip():
            search_term = f"%{search.strip()}%"
            filters.append(
                or_(
                    Doctor.full_name.ilike(search_term),
                    Doctor.phone.ilike(search_term),
                    Doctor.license_number.ilike(search_term),
                    DoctorTimeOff.reason.ilike(search_term),
                    cast(DoctorTimeOff.id, String).ilike(search_term),
                )
            )

        count_statement = (
            select(func.count(DoctorTimeOff.id))
            .join(Doctor, Doctor.id == DoctorTimeOff.doctor_id)
            .where(*filters)
        )
        total_count = self.db.scalar(count_statement) or 0

        statement = (
            select(DoctorTimeOff, Doctor)
            .join(Doctor, Doctor.id == DoctorTimeOff.doctor_id)
            .where(*filters)
            .order_by(
                DoctorTimeOff.start_at.desc(),
                DoctorTimeOff.id.desc(),
            )
            .offset((page - 1) * limit)
            .limit(limit)
        )

        rows = list(self.db.execute(statement).all())
        return [(row[0], row[1]) for row in rows], total_count

    def get_by_doctor(
        self,
        doctor_id: int,
        start_from: date | None = None,
        end_before: date | None = None,
    ) -> list[DoctorTimeOff]:

        statement = select(DoctorTimeOff).where(
            DoctorTimeOff.doctor_id == doctor_id
        )

        if start_from is not None:
            statement = statement.where(
                DoctorTimeOff.end_at >= start_from
            )

        if end_before is not None:
            statement = statement.where(
                DoctorTimeOff.start_at < end_before
            )

        statement = statement.order_by(
            DoctorTimeOff.start_at.asc()
        )

        return list(self.db.scalars(statement).all())

    def has_overlap(
        self,
        doctor_id: int,
        start_at: date,
        end_at: date,
        exclude_id: int | None = None,
    ) -> bool:

        statement = (
            select(DoctorTimeOff.id)
            .where(
                DoctorTimeOff.doctor_id == doctor_id,
                DoctorTimeOff.start_at <= end_at,
                DoctorTimeOff.end_at >= start_at,
            )
        )

        if exclude_id is not None:
            statement = statement.where(
                DoctorTimeOff.id != exclude_id
            )

        statement = statement.limit(1)

        return self.db.scalar(statement) is not None

    def get_scheduled_appointments_in_period(
        self,
        doctor_id: int,
        start_at: date,
        end_at: date,
    ) -> list[Appointment]:

        statement = (
            select(Appointment)
            .where(
                Appointment.doctor_id == doctor_id,
                Appointment.status == AppointmentStatus.SCHEDULED,
                Appointment.appointment_date >= start_at,
                Appointment.appointment_date <= end_at,
            )
            .order_by(
                Appointment.appointment_date,
                Appointment.appointment_time,
            )
        )

        return list(self.db.scalars(statement).all())

    def update_fields(
        self,
        time_off: DoctorTimeOff,
        update_data: dict,
    ) -> DoctorTimeOff:

        for field, value in update_data.items():
            setattr(time_off, field, value)

        self.db.flush()

        return time_off


    def get_by_id_for_update(
        self,
        time_off_id: int
    ) -> DoctorTimeOff | None:

        statement = (
            select(DoctorTimeOff)
            .where(DoctorTimeOff.id == time_off_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        return self.db.scalar(statement)

    def has_time_off_on(
        self,
        doctor_id: int,
        appointment_date: date,
    ) -> bool:

        statement = (
            select(DoctorTimeOff.id)
            .where(
                DoctorTimeOff.doctor_id == doctor_id,
                DoctorTimeOff.start_at <= appointment_date,
                DoctorTimeOff.end_at >= appointment_date,
            )
            .limit(1)
            .with_for_update()
        )

        return self.db.scalar(statement) is not None


    def delete_by_id(self, time_off_id: int) -> bool:

        time_off = self.get_by_id(time_off_id)

        if time_off is None:
            return False

        self.db.delete(time_off)
        self.db.flush()

        return True