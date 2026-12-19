from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import and_, case, extract, func, or_, select
from sqlalchemy.orm import Session

from app.enums import AppointmentStatus, BillingStatus
from app.models.appointment import Appointment
from app.models.billing import Billing
from app.models.doctor import Doctor
from app.models.patient import Patient
from app.models.visit import Visit


class ReportRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_patient_counts(
        self,
        previous_start: datetime,
        current_start: datetime,
        current_end: datetime,
    ) -> tuple[int, int]:
        previous_period = and_(
            Patient.created_at >= previous_start,
            Patient.created_at < current_start,
        )
        current_period = and_(
            Patient.created_at >= current_start,
            Patient.created_at < current_end,
        )
        row = self.db.execute(
            select(
                func.count(case((current_period, Patient.id))).label(
                    "current_count"
                ),
                func.count(case((previous_period, Patient.id))).label(
                    "previous_count"
                ),
            )
        ).one()
        return row.current_count, row.previous_count

    def get_appointment_summary(
        self,
        previous_start: date,
        current_start: date,
        current_end: date,
    ) -> dict[str, int]:
        previous_period = and_(
            Appointment.appointment_date >= previous_start,
            Appointment.appointment_date < current_start,
        )
        current_period = and_(
            Appointment.appointment_date >= current_start,
            Appointment.appointment_date < current_end,
        )

        columns = [
            func.count(case((current_period, Appointment.id))).label(
                "current_total"
            ),
            func.count(case((previous_period, Appointment.id))).label(
                "previous_total"
            ),
        ]
        for period_name, period in (
            ("current", current_period),
            ("previous", previous_period),
        ):
            for status_name, status in (
                ("scheduled", AppointmentStatus.SCHEDULED),
                ("completed", AppointmentStatus.COMPLETED),
                ("cancelled", AppointmentStatus.CANCELLED),
                ("no_show", AppointmentStatus.NO_SHOW),
            ):
                columns.append(
                    func.count(
                        case(
                            (
                                and_(
                                    period,
                                    Appointment.status == status,
                                ),
                                Appointment.id,
                            )
                        )
                    ).label(f"{period_name}_{status_name}")
                )

        row = self.db.execute(select(*columns)).one()
        return dict(row._mapping)

    def get_visit_counts(
        self,
        previous_start: datetime,
        current_start: datetime,
        current_end: datetime,
    ) -> tuple[int, int]:
        current_visits = (
            select(func.count(Visit.id))
            .where(
                Visit.created_at >= current_start,
                Visit.created_at < current_end,
            )
            .scalar_subquery()
        )
        previous_visits = (
            select(func.count(Visit.id))
            .where(
                Visit.created_at >= previous_start,
                Visit.created_at < current_start,
            )
            .scalar_subquery()
        )
        row = self.db.execute(
            select(
                current_visits.label("current_count"),
                previous_visits.label("previous_count"),
            )
        ).one()
        return row.current_count, row.previous_count

    def get_doctor_performance(
        self,
        start_date: date,
        end_date: date,
    ) -> list[dict[str, int | str]]:
        status_columns = {
            "scheduled": AppointmentStatus.SCHEDULED,
            "completed": AppointmentStatus.COMPLETED,
            "cancelled": AppointmentStatus.CANCELLED,
            "no_show": AppointmentStatus.NO_SHOW,
        }
        count_columns = {
            name: func.count(
                case((Appointment.status == status, Appointment.id))
            ).label(name)
            for name, status in status_columns.items()
        }
        total_appointments = func.count(Appointment.id).label(
            "total_appointments"
        )

        rows = self.db.execute(
            select(
                Doctor.id.label("doctor_id"),
                Doctor.full_name.label("doctor_name"),
                total_appointments,
                *count_columns.values(),
            )
            .join(Doctor, Appointment.doctor_id == Doctor.id)
            .where(
                Appointment.appointment_date >= start_date,
                Appointment.appointment_date < end_date,
            )
            .group_by(Doctor.id, Doctor.full_name)
            .order_by(
                count_columns["completed"].desc(),
                total_appointments.desc(),
                Doctor.full_name.asc(),
            )
        ).all()

        return [dict(row._mapping) for row in rows]

    def get_daily_revenue(
        self,
        previous_start: datetime,
        current_end: datetime,
    ) -> list[tuple[date, Decimal]]:
        paid_year = extract("year", Billing.paid_at)
        paid_month = extract("month", Billing.paid_at)
        paid_day = extract("day", Billing.paid_at)
        rows = self.db.execute(
            select(
                paid_year.label("year"),
                paid_month.label("month"),
                paid_day.label("day"),
                func.sum(Billing.amount).label("amount"),
            )
            .where(
                Billing.status == BillingStatus.PAID,
                Billing.paid_at.is_not(None),
                Billing.paid_at >= previous_start,
                Billing.paid_at < current_end,
            )
            .group_by(paid_year, paid_month, paid_day)
            .order_by(paid_year, paid_month, paid_day)
        ).all()
        return [
            (date(int(row.year), int(row.month), int(row.day)), row.amount)
            for row in rows
        ]

    def get_financial_summary(
        self,
        current_start: datetime,
        current_end: datetime,
        outstanding_as_of: datetime,
    ) -> dict[str, int | Decimal]:
        invoices_created = and_(
            Billing.created_at >= current_start,
            Billing.created_at < current_end,
        )
        collected = and_(
            Billing.status == BillingStatus.PAID,
            Billing.paid_at.is_not(None),
            Billing.paid_at >= current_start,
            Billing.paid_at < current_end,
        )
        outstanding = and_(
            Billing.created_at < outstanding_as_of,
            or_(
                Billing.paid_at.is_(None),
                Billing.paid_at >= outstanding_as_of,
            ),
        )

        row = self.db.execute(
            select(
                func.count(
                    case((invoices_created, Billing.id))
                ).label("invoices_created_count"),
                func.coalesce(
                    func.sum(
                        case((invoices_created, Billing.amount), else_=0)
                    ),
                    0,
                ).label("invoices_created_amount"),
                func.count(
                    case((collected, Billing.id))
                ).label("collected_count"),
                func.coalesce(
                    func.sum(
                        case((collected, Billing.amount), else_=0)
                    ),
                    0,
                ).label("collected_amount"),
                func.count(
                    case((outstanding, Billing.id))
                ).label("outstanding_count"),
                func.coalesce(
                    func.sum(
                        case((outstanding, Billing.amount), else_=0)
                    ),
                    0,
                ).label("outstanding_amount"),
            )
        ).one()

        return dict(row._mapping)
