from datetime import date
from decimal import Decimal

from sqlalchemy import case, select, update, func
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.models.appointment import Appointment
from app.models.billing import Billing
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
    ) -> tuple[list[dict[str, object]], int, int]:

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

        total_unpaid_statement = count_statement.where(
            *filters,
            Billing.status == BillingStatus.UNPAID
        )
        total_unpaid = self.db.scalar(total_unpaid_statement) or 0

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
                Appointment.appointment_date,
                Appointment.reason,
            )
            .join(Visit, Visit.id == Billing.visit_id)
            .join(Appointment, Appointment.id == Visit.appointment_id)
            .join(Patient, Patient.id == Appointment.patient_id)
            .where(*filters)
            .order_by(Billing.id.desc())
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
                "appointment_date": appointment_date,
                "reason": reason,
            }
            for (
                billing,
                patient_id,
                first_name,
                last_name,
                appointment_id,
                appointment_date,
                reason,
            ) in rows
        ]

        return items, total_count, total_unpaid

    def get_summary(
        self,
        date_from: date | None,
        date_to: date | None
    ) -> dict[str, int | Decimal]:

        statement = (
            select(
                func.count(Billing.id).label("total_count"),
                func.coalesce(func.sum(Billing.amount), 0).label(
                    "total_amount"
                ),
                func.count(
                    case(
                        (Billing.status == BillingStatus.PAID, Billing.id)
                    )
                ).label("paid_count"),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                Billing.status == BillingStatus.PAID,
                                Billing.amount
                            ),
                            else_=0
                        )
                    ),
                    0
                ).label("paid_amount"),
                func.count(
                    case(
                        (Billing.status == BillingStatus.UNPAID, Billing.id)
                    )
                ).label("unpaid_count"),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                Billing.status == BillingStatus.UNPAID,
                                Billing.amount
                            ),
                            else_=0
                        )
                    ),
                    0
                ).label("unpaid_amount"),
            )
            .join(Visit, Visit.id == Billing.visit_id)
            .join(Appointment, Appointment.id == Visit.appointment_id)
            .where(*self._date_filters(date_from, date_to))
        )

        result = self.db.execute(statement).one()
        return dict(result._mapping)

    def get_unpaid_count(self) -> int:

        statement = select(func.count(Billing.id)).where(
            Billing.status == BillingStatus.UNPAID
        )
        return self.db.scalar(statement) or 0

    @staticmethod
    def _date_filters(
        date_from: date | None,
        date_to: date | None
    ) -> list[ColumnElement[bool]]:

        filters = []
        if date_from is not None:
            filters.append(Appointment.appointment_date >= date_from)
        if date_to is not None:
            filters.append(Appointment.appointment_date <= date_to)
        return filters

    def update(
        self,
        billing_id: int,
        billing_data: BillingUpdate
    ) -> Billing | None:

        billing = self.get_by_id(billing_id)

        if billing is None:
            return None

        update_data = billing_data.model_dump(
            exclude_unset=True
        )

        try:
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