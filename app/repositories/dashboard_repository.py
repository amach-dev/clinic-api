from typing import Any

from sqlalchemy import extract, func, select
from sqlalchemy.orm import Session

from app.enums import AppointmentStatus, BillingStatus
from app.models.appointment import Appointment
from app.models.billing import Billing
from app.models.doctor import Doctor
from app.models.patient import Patient
from app.models.visit import Visit


class DashboardRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_stats(self) -> dict[str, int]:
        current_year = extract("year", func.current_date())
        current_month = extract("month", func.current_date())

        total_patients = (
            select(func.count(Patient.id))
            .scalar_subquery()
            .label("total_patients")
        )
        upcoming_appointments = (
            select(func.count(Appointment.id))
            .where(
                Appointment.appointment_date == func.current_date(),
                Appointment.appointment_time >= func.current_time(),
                Appointment.status == AppointmentStatus.SCHEDULED,
            )
            .scalar_subquery()
            .label("upcoming_appointments")
        )
        new_patients_this_month = (
            select(func.count(Patient.id))
            .where(
                extract("year", Patient.created_at) == current_year,
                extract("month", Patient.created_at) == current_month,
            )
            .scalar_subquery()
            .label("new_patients_this_month")
        )
        completed_visits_this_month = (
            select(func.count(Visit.id))
            .join(Appointment, Appointment.id == Visit.appointment_id)
            .where(
                Appointment.status == AppointmentStatus.COMPLETED,
                Appointment.completed_at.is_not(None),
                extract("year", Appointment.completed_at) == current_year,
                extract("month", Appointment.completed_at) == current_month,
            )
            .scalar_subquery()
            .label("completed_visits_this_month")
        )

        row = self.db.execute(
            select(
                total_patients,
                upcoming_appointments,
                new_patients_this_month,
                completed_visits_this_month,
            )
        ).one()
        return dict(row._mapping)

    def get_today_appointments(self) -> list[dict[str, Any]]:
        rows = self.db.execute(
            select(
                Appointment.id,
                Appointment.patient_id,
                Appointment.appointment_time,
                Appointment.status,
                Patient.first_name,
                Patient.last_name,
                Doctor.id.label("doctor_id"),
                Doctor.full_name.label("doctor_full_name"),
                Doctor.specialization.label("doctor_specialization"),
            )
            .join(Patient, Patient.id == Appointment.patient_id)
            .outerjoin(Doctor, Doctor.id == Appointment.doctor_id)
            .where(
                Appointment.appointment_date == func.current_date(),
                Appointment.appointment_time >= func.current_time(),
                Appointment.status == AppointmentStatus.SCHEDULED,
            )
            .order_by(Appointment.appointment_time.asc(), Appointment.id.asc())
            .limit(5)
        ).mappings().all()
        return [dict(row) for row in rows]

    def get_recent_activities(
        self,
        *,
        include_payments: bool = True,
        include_registered: bool = True,
    ) -> list[dict[str, Any]]:
        visit_rows = self.db.execute(
            select(
                Appointment.completed_at.label("date"),
                Patient.first_name,
                Patient.last_name,
                Visit.diagnosis,
            )
            .join(Appointment, Appointment.id == Visit.appointment_id)
            .join(Patient, Patient.id == Appointment.patient_id)
            .where(
                Appointment.status == AppointmentStatus.COMPLETED,
                Appointment.completed_at.is_not(None),
            )
            .order_by(Appointment.completed_at.desc())
            .limit(3)
        ).mappings().all()

        payment_rows = (
            self.db.execute(
                select(
                    Billing.paid_at.label("date"),
                    Patient.first_name,
                    Patient.last_name,
                    Billing.amount,
                )
                .join(Visit, Visit.id == Billing.visit_id)
                .join(Appointment, Appointment.id == Visit.appointment_id)
                .join(Patient, Patient.id == Appointment.patient_id)
                .where(
                    Billing.status == BillingStatus.PAID,
                    Billing.paid_at.is_not(None),
                )
                .order_by(Billing.paid_at.desc())
                .limit(3)
            ).mappings().all()
            if include_payments
            else []
        )

        registered_rows = (
            self.db.execute(
                select(
                    Patient.created_at.label("date"),
                    Patient.first_name,
                    Patient.last_name,
                )
                .order_by(Patient.created_at.desc())
                .limit(2)
            ).mappings().all()
            if include_registered
            else []
        )

        activities = [
            {"type": "visit", **dict(row)} for row in visit_rows
        ]
        activities.extend(
            {"type": "payment", **dict(row)} for row in payment_rows
        )
        activities.extend(
            {"type": "registered", **dict(row)} for row in registered_rows
        )
        activities.sort(key=lambda activity: activity["date"], reverse=True)
        return activities[:8]
