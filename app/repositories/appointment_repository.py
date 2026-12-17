from datetime import date, time
from sqlalchemy import delete, select, update, func
from sqlalchemy.orm import Session, joinedload, selectinload

from app.enums import AppointmentStatus
from app.models.appointment import Appointment
from app.models.patient import Patient
from app.models.visit import Visit
from app.schemas.appointment import AppointmentCreate


class AppointmentRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        appointment_data: AppointmentCreate
    ) -> Appointment:

        appointment = Appointment(
            **appointment_data.model_dump()
        )

        self.db.add(appointment)
        self.db.flush()

        return appointment

    def get_by_id(
        self,
        appointment_id: int
    ) -> Appointment | None:

        return self.db.get(Appointment, appointment_id)

    def get_details_by_id(
        self,
        appointment_id: int
    ) -> Appointment | None:

        statement = (
            select(Appointment)
            .options(
                joinedload(Appointment.patient),
                joinedload(Appointment.doctor),
                selectinload(Appointment.visit).selectinload(
                    Visit.prescriptions
                ),
                selectinload(Appointment.visit).selectinload(
                    Visit.lab_orders
                ),
                selectinload(Appointment.visit).selectinload(
                    Visit.billing
                ),
            )
            .where(Appointment.id == appointment_id)
        )

        return self.db.scalar(statement)

    def get_by_patient(
        self,
        patient_id: int,
        skip: int = 0,
        limit: int = 10
    ) -> list[Appointment]:

        statement = (
            select(Appointment)
            .options(selectinload(Appointment.doctor))
            .where(Appointment.patient_id == patient_id)
            .order_by(
                Appointment.appointment_date,
                Appointment.appointment_time
            )
            .offset(skip)
            .limit(limit)
        )

        return list(self.db.scalars(statement).all())

    def get_all(
        self,
        page: int,
        limit: int,
        appointment_date: date | None = None,
        doctor_id: int | None = None,
    ) -> tuple[list[tuple[Appointment, str, str]], int]:

        filters = []

        if appointment_date is not None:
            filters.append(
                Appointment.appointment_date == appointment_date
            )

        if doctor_id is not None:
            filters.append(
                Appointment.doctor_id == doctor_id
            )
        # Count matching appointments before pagination
        count_statement = (
            select(func.count(Appointment.id))
            .join(
                Patient,
                Patient.id == Appointment.patient_id
            )
            .where(*filters)
        )

        total_count = self.db.scalar(count_statement) or 0

        # Fetch appointments and patient names in one JOIN
        statement = (
            select(
                Appointment,
                Patient.first_name,
                Patient.last_name,
            )
            .join(
                Patient,
                Patient.id == Appointment.patient_id
            )
            .options(selectinload(Appointment.doctor))
            .where(*filters)
            .order_by(
                Appointment.appointment_date.asc(),
                Appointment.appointment_time.asc(),
                Appointment.id.asc(),
            )
            .offset((page - 1) * limit)
            .limit(limit)
        )

        rows = self.db.execute(statement).all()

        return list(rows), total_count

    def change_status_if_scheduled(
        self,
        appointment_id: int,
        new_status: AppointmentStatus
    ) -> bool:

        statement = (
            update(Appointment)
            .where(
                Appointment.id == appointment_id,
                Appointment.status == AppointmentStatus.SCHEDULED
            )
            .values(
                status=new_status,
                updated_at=func.now()
            )
        )

        result = self.db.execute(statement)

        return result.rowcount == 1

    def get_by_id_for_update(
        self,
        appointment_id: int
    ) -> Appointment | None:

        statement = (
            select(Appointment)
            .where(Appointment.id == appointment_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        return self.db.scalar(statement)

    def has_visit(self, appointment_id: int) -> bool:

        statement = (
            select(Visit.id)
            .where(Visit.appointment_id == appointment_id)
            .limit(1)
        )

        return self.db.scalar(statement) is not None

    def delete_by_id(self, appointment_id: int) -> bool:

        statement = delete(Appointment).where(
            Appointment.id == appointment_id
        )

        result = self.db.execute(statement)

        return result.rowcount == 1
    
    def has_scheduled_conflict(
        self,
        doctor_id: int,
        appointment_date: date,
        appointment_time: time,
        exclude_appointment_id: int | None = None,
    ) -> bool:

        statement = (
            select(Appointment.id)
            .where(
                Appointment.doctor_id == doctor_id,
                Appointment.appointment_date == appointment_date,
                Appointment.appointment_time == appointment_time,
                Appointment.status == AppointmentStatus.SCHEDULED,
            )
        )

        if exclude_appointment_id is not None:
            statement = statement.where(
                Appointment.id != exclude_appointment_id
            )

        statement = (
            statement
            .limit(1)
            .with_for_update()
        )

        return self.db.scalar(statement) is not None
    
    def update_fields(
        self,
        appointment: Appointment,
        update_data: dict,
    ) -> Appointment:

        for field, value in update_data.items():
            setattr(appointment, field, value)

        self.db.flush()

        return appointment