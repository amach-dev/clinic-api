from datetime import date, datetime, time, timedelta

from sqlalchemy import select, update, func
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.models.appointment import Appointment
from app.models.billing import Billing
from app.models.doctor import Doctor
from app.models.patient import Patient
from app.models.visit import Visit
from app.schemas.billing import BillingCreate, BillingUpdate

from app.enums import BillingStatus

class BillingRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, billing_data: BillingCreate) -> Billing:

        billing = Billing(**billing_data.model_dump())

        self.db.add(billing)
        self.db.flush()

        return billing

    def get_by_id(self, billing_id: int) -> Billing | None:

        return self.db.get(Billing, billing_id)

    def get_by_visit(self, visit_id: int) -> Billing | None:

        statement = select(Billing).where(
            Billing.visit_id == visit_id
        )

        return self.db.scalar(statement)

    def get_all(
        self,
        search: str | None,
        status: str,
        date_from: date | None,
        date_to: date | None,
        page: int,
        limit: int
    ) -> tuple[list[dict[str, object]], int]:

        filters = self._date_filters(date_from, date_to)

        if search:
            search_term = f"%{search}%"
            filters.append(
                (Patient.first_name + " " + Patient.last_name).ilike(
                    search_term
                )
                | Patient.first_name.ilike(search_term)
                | Patient.last_name.ilike(search_term)
                | Patient.phone.ilike(search_term)
            )

        joins = (
            (Visit, Visit.id == Billing.visit_id),
            (Appointment, Appointment.id == Visit.appointment_id),
            (Patient, Patient.id == Appointment.patient_id),
        )

        count_statement = select(func.count(Billing.id))
        for model, condition in joins:
            count_statement = count_statement.join(model, condition)

        if status != "all":
            filters.append(Billing.status == BillingStatus(status))

        total_count_statement = count_statement.where(*filters)
        total_count = self.db.scalar(total_count_statement) or 0

        statement = (
            select(
                Billing,
                Patient.id.label("patient_id"),
                Patient.first_name,
                Patient.last_name,
                Appointment.id.label("appointment_id"),
                Doctor.full_name.label("doctor_name"),
                Visit.created_at.label("visit_created_at"),
            )
            .join(Visit, Visit.id == Billing.visit_id)
            .join(Appointment, Appointment.id == Visit.appointment_id)
            .join(Patient, Patient.id == Appointment.patient_id)
            .outerjoin(Doctor, Doctor.id == Appointment.doctor_id)
            .where(*filters)
            .order_by(Visit.created_at.desc(), Billing.id.desc())
            .offset((page - 1) * limit)
            .limit(limit)
        )

        rows = self.db.execute(statement).all()
        items = [
            {
                "id": billing.id,
                "visit_id": billing.visit_id,
                "amount": billing.amount,
                "status": billing.status,
                "created_at": billing.created_at,
                "updated_at": billing.updated_at,
                "paid_at": billing.paid_at,
                "patient_id": patient_id,
                "first_name": first_name,
                "last_name": last_name,
                "appointment_id": appointment_id,
                "doctor_name": doctor_name,
                "visit_created_at": visit_created_at,
            }
            for (
                billing,
                patient_id,
                first_name,
                last_name,
                appointment_id,
                doctor_name,
                visit_created_at,
            ) in rows
        ]

        return items, total_count

    @staticmethod
    def _date_filters(
        date_from: date | None,
        date_to: date | None
    ) -> list[ColumnElement[bool]]:

        filters = []
        if date_from is not None:
            filters.append(
                Visit.created_at >= datetime.combine(date_from, time.min)
            )
        if date_to is not None:
            filters.append(
                Visit.created_at < datetime.combine(
                    date_to + timedelta(days=1),
                    time.min,
                )
            )
        return filters

    def update(
        self,
        billing_id: int,
        billing_data: BillingUpdate
    ) -> Billing | None | bool:

        update_data = billing_data.model_dump(exclude_unset=True)

        try:
            billing = self.db.scalar(
                select(Billing)
                .where(Billing.id == billing_id)
                .with_for_update()
            )

            if billing is None:
                self.db.rollback()
                return None

            if billing.status != BillingStatus.UNPAID:
                self.db.rollback()
                return False

            for field, value in update_data.items():
                setattr(billing, field, value)

            self.db.commit()
            self.db.refresh(billing)

        except Exception:
            self.db.rollback()
            raise

        return billing

    def mark_as_paid(self, billing_id: int) -> bool:

        statement = (
            update(Billing)
            .where(
                Billing.id == billing_id,
                Billing.status == BillingStatus.UNPAID
            )
            .values(
                status=BillingStatus.PAID,
                paid_at=func.now(),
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