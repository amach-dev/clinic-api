from sqlalchemy import select, update, func
from sqlalchemy.orm import Session

from app.enums import AppointmentStatus
from app.models.appointment import Appointment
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

        try:
            self.db.add(appointment)
            self.db.commit()
            self.db.refresh(appointment)

        except Exception:
            self.db.rollback()
            raise

        return appointment

    def get_by_id(
        self,
        appointment_id: int
    ) -> Appointment | None:

        return self.db.get(Appointment, appointment_id)

    def get_by_patient(
        self,
        patient_id: int,
        skip: int = 0,
        limit: int = 10
    ) -> list[Appointment]:

        statement = (
            select(Appointment)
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
        skip: int = 0,
        limit: int = 10
    ) -> list[Appointment]:

        statement = (
            select(Appointment)
            .order_by(
                Appointment.appointment_date,
                Appointment.appointment_time
            )
            .offset(skip)
            .limit(limit)
        )

        return list(self.db.scalars(statement).all())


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

        try:
            result = self.db.execute(statement)
            self.db.commit()

            return result.rowcount == 1

        except Exception:
            self.db.rollback()
            raise

    def get_by_id_for_update(
        self,
        appointment_id: int
    ) -> Appointment | None:

        statement = (
            select(Appointment)
            .where(Appointment.id == appointment_id)
            .with_for_update()
        )

        return self.db.scalar(statement)