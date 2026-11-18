from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import and_, case, extract, func, select, or_
from sqlalchemy.orm import Session

from app.enums import AppointmentStatus, BillingStatus
from app.models.appointment import Appointment
from app.models.billing import Billing
from app.models.lab_order import LabOrder
from app.models.patient import Patient
from app.models.prescription import Prescription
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

    def get_clinical_activity(
        self,
        previous_start: datetime,
        current_start: datetime,
        current_end: datetime,
    ) -> dict[str, int]:
        current_visits = (
            select(func.count(Visit.id))
            .where(
                Visit.created_at >= current_start,
                Visit.created_at < current_end,
            )
            .scalar_subquery()
            .label("current_visits")
        )
        previous_visits = (
            select(func.count(Visit.id))
            .where(
                Visit.created_at >= previous_start,
                Visit.created_at < current_start,
            )
            .scalar_subquery()
            .label("previous_visits")
        )
        prescriptions_created = (
            select(func.count(Prescription.id))
            .where(
                Prescription.created_at >= current_start,
                Prescription.created_at < current_end,
            )
            .scalar_subquery()
            .label("prescriptions_created")
        )
        lab_orders_created = (
            select(func.count(LabOrder.id))
            .where(
                LabOrder.created_at >= current_start,
                LabOrder.created_at < current_end,
            )
            .scalar_subquery()
            .label("lab_orders_created")
        )
        row = self.db.execute(
            select(
                current_visits,
                previous_visits,
                prescriptions_created,
                lab_orders_created,
            )
        ).one()
        return dict(row._mapping)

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
    ) -> dict[str, int | Decimal]:

        # Paid invoices: use payment date
        paid_period = and_(
            Billing.status == BillingStatus.PAID,
            Billing.paid_at.is_not(None),
            Billing.paid_at >= current_start,
            Billing.paid_at < current_end,
        )

        # Unpaid invoices: use creation date
        unpaid_period = and_(
            Billing.status == BillingStatus.UNPAID,
            Billing.created_at >= current_start,
            Billing.created_at < current_end,
        )

        # Include each invoice according to its activity in this period
        period_invoices = or_(
            paid_period,
            unpaid_period,
        )

        row = self.db.execute(
            select(
                func.count(
                    case((period_invoices, Billing.id))
                ).label("total_invoices"),

                func.coalesce(
                    func.sum(
                        case(
                            (period_invoices, Billing.amount),
                            else_=0,
                        )
                    ),
                    0,
                ).label("total_amount"),

                func.count(
                    case((paid_period, Billing.id))
                ).label("paid_count"),

                func.coalesce(
                    func.sum(
                        case(
                            (paid_period, Billing.amount),
                            else_=0,
                        )
                    ),
                    0,
                ).label("paid_amount"),

                func.count(
                    case((unpaid_period, Billing.id))
                ).label("unpaid_count"),

                func.coalesce(
                    func.sum(
                        case(
                            (unpaid_period, Billing.amount),
                            else_=0,
                        )
                    ),
                    0,
                ).label("unpaid_amount"),
            )
        ).one()

        return dict(row._mapping)
