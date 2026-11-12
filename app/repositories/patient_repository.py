from decimal import Decimal

from sqlalchemy import (
    select,
    func,
    or_,
    and_,
    Numeric,
    literal,
)
from sqlalchemy.orm import Session

from app.models.patient import Patient
from app.models.appointment import Appointment
from app.models.visit import Visit
from app.models.billing import Billing


from app.schemas.patient import PatientCreate, PatientUpdate

from datetime import datetime



from app.enums import AppointmentStatus, BillingStatus
class PatientRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, patient_data: PatientCreate) -> Patient:

        patient = Patient(
            **patient_data.model_dump()
        )

        try:
            self.db.add(patient)
            self.db.commit()
            self.db.refresh(patient)

        except Exception:
            self.db.rollback()
            raise

        return patient


    def update(
        self,
        patient_id: int,
        patient_data: PatientUpdate
    ) -> Patient | None:

        patient = self.get_by_id(patient_id)

        if patient is None:
            return None

        update_data = patient_data.model_dump(
            exclude_unset=True
        )

        try:
            for field, value in update_data.items():
                setattr(patient, field, value)

            self.db.commit()
            self.db.refresh(patient)

        except Exception:
            self.db.rollback()
            raise

        return patient


    def delete(self, patient_id: int) -> bool:

        patient = self.get_by_id(patient_id)

        if patient is None:
            return False

        try:
            self.db.delete(patient)
            self.db.commit()

        except Exception:
            self.db.rollback()
            raise

        return True

    def get_by_id(self, patient_id: int) -> Patient | None:

        return self.db.get(Patient, patient_id)

    def get_all(
        self,
        page: int,
        limit: int,
        search: str | None = None,
    ) -> tuple[list[tuple[Patient, Decimal]], int]:

        filters = []

        # Search by first name, last name, phone or full name
        if search and search.strip():

            search_term = f"%{search.strip()}%"

            filters.append(
                or_(
                    Patient.first_name.ilike(search_term),
                    Patient.last_name.ilike(search_term),
                    Patient.phone.ilike(search_term),
                    func.concat(
                        Patient.first_name,
                        " ",
                        Patient.last_name
                    ).ilike(search_term),
                )
            )

        # Count patients after applying search
        count_statement = (
            select(func.count(Patient.id))
            .where(*filters)
        )

        total_count = self.db.scalar(count_statement) or 0

        # Aggregate unpaid billing amounts per patient
        unpaid_balance_subquery = (
            select(
                Appointment.patient_id.label("patient_id"),
                func.sum(Billing.amount).label("balance"),
            )
            .select_from(Billing)
            .join(
                Visit,
                Billing.visit_id == Visit.id
            )
            .join(
                Appointment,
                Visit.appointment_id == Appointment.id
            )
            .where(
                Billing.status == BillingStatus.UNPAID
            )
            .group_by(
                Appointment.patient_id
            )
            .subquery()
        )

        # Get patients with their unpaid balance
        statement = (
            select(
                Patient,
                func.coalesce(
                    unpaid_balance_subquery.c.balance,
                    literal(
                        Decimal("0.00"),
                        type_=Numeric(12, 2)
                    )
                ).label("balance"),
            )
            .outerjoin(
                unpaid_balance_subquery,
                unpaid_balance_subquery.c.patient_id == Patient.id
            )
            .where(*filters)
            .order_by(
                Patient.created_at.desc(),
                Patient.id.desc()
            )
            .offset((page - 1) * limit)
            .limit(limit)
        )

        rows = self.db.execute(statement).all()

        results = [
            (patient, balance)
            for patient, balance in rows
        ]

        return results, total_count

    def get_options(
        self,
        search: str | None = None,
        limit: int = 50,
    ) -> list[dict]:

        statement = select(
            Patient.id,
            Patient.first_name,
            Patient.last_name,
        )

        if search and search.strip():
            search_term = f"%{search.strip()}%"

            statement = statement.where(
                or_(
                    Patient.first_name.ilike(search_term),
                    Patient.last_name.ilike(search_term),
                    func.concat(
                        Patient.first_name,
                        " ",
                        Patient.last_name
                    ).ilike(search_term),
                )
            )

        statement = (
            statement
            .order_by(
                Patient.last_name.asc(),
                Patient.first_name.asc(),
                Patient.id.asc()
            )
            .limit(limit)
        )

        return [
            dict(row)
            for row in self.db.execute(statement).mappings().all()
        ]


    def get_profile(self, patient_id: int) -> dict | None:

        patient = self.get_by_id(patient_id)

        if patient is None:
            return None

        now = datetime.now()

        # 1. Appointments count
        appointments_count = self.db.scalar(
            select(func.count(Appointment.id)).where(
                Appointment.patient_id == patient_id
            )
        ) or 0

        # 2. Visits count and last visit date
        visit_stats = self.db.execute(
            select(
                func.count(Visit.id),
                func.max(Visit.created_at),
            )
            .join(
                Appointment,
                Visit.appointment_id == Appointment.id
            )
            .where(
                Appointment.patient_id == patient_id
            )
        ).one()

        visits_count = visit_stats[0] or 0
        last_visit_at = visit_stats[1]

        # 3. Next scheduled appointment
        next_appointment = self.db.scalar(
            select(Appointment)
            .where(
                Appointment.patient_id == patient_id,
                Appointment.status == AppointmentStatus.SCHEDULED,
                or_(
                    Appointment.appointment_date > now.date(),
                    and_(
                        Appointment.appointment_date == now.date(),
                        Appointment.appointment_time >= now.time().replace(
                            microsecond=0
                        ),
                    ),
                ),
            )
            .order_by(
                Appointment.appointment_date.asc(),
                Appointment.appointment_time.asc(),
            )
            .limit(1)
        )

        # 4. Outstanding balance
        balance = self.db.scalar(
            select(
                func.coalesce(
                    func.sum(Billing.amount),
                    Decimal("0.00"),
                )
            )
            .select_from(Billing)
            .join(
                Visit,
                Billing.visit_id == Visit.id
            )
            .join(
                Appointment,
                Visit.appointment_id == Appointment.id
            )
            .where(
                Appointment.patient_id == patient_id,
                Billing.status == BillingStatus.UNPAID,
            )
        ) or Decimal("0.00")

        # 5. Visits history with appointment information
        visit_rows = self.db.execute(
            select(
                Visit,
                Appointment.appointment_date,
                Appointment.reason,
            )
            .join(
                Appointment,
                Visit.appointment_id == Appointment.id
            )
            .where(
                Appointment.patient_id == patient_id
            )
            .order_by(
                Visit.created_at.desc(),
                Visit.id.desc(),
            )
        ).all()

        visits = [
            {
                "id": visit.id,
                "appointment_id": visit.appointment_id,
                "appointment_date": appointment_date,
                "reason": appointment_reason,
                "diagnosis": visit.diagnosis,
                "notes": visit.notes,
                "created_at": visit.created_at,
            }
            for visit, appointment_date, appointment_reason in visit_rows
        ]

        # 6. Billings history with appointment information
        billing_rows = self.db.execute(
            select(
                Billing,
                Appointment.appointment_date,
                Appointment.reason,
            )
            .join(
                Visit,
                Billing.visit_id == Visit.id
            )
            .join(
                Appointment,
                Visit.appointment_id == Appointment.id
            )
            .where(
                Appointment.patient_id == patient_id
            )
            .order_by(
                Billing.created_at.desc(),
                Billing.id.desc(),
            )
        ).all()

        billings = [
            {
                "id": billing.id,
                "visit_id": billing.visit_id,
                "appointment_date": appointment_date,
                "reason": appointment_reason,
                "amount": billing.amount,
                "status": billing.status,
                "created_at": billing.created_at,
                "paid_at": billing.paid_at,
            }
            for billing, appointment_date, appointment_reason in billing_rows
        ]

        return {
            "patient": patient,

            "statistics": {
                "appointments_count": appointments_count,
                "visits_count": visits_count,
                "last_visit_at": last_visit_at,
                "next_appointment": next_appointment,
                "balance": balance,
            },

            "visits": visits,
            "billings": billings,
        }