from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel


ChangeStatus = Literal["increased", "decreased", "unchanged"]


class CountComparison(BaseModel):
    current: int
    previous: int
    change_percentage: Decimal | None
    change_status: ChangeStatus


class PeriodAppointments(BaseModel):
    total: int
    scheduled: int
    completed: int
    cancelled: int
    no_show: int


class AppointmentsReport(BaseModel):
    current: PeriodAppointments
    previous: PeriodAppointments
    change_percentage: Decimal | None
    change_status: ChangeStatus


class ClinicalActivityReport(BaseModel):
    visits: CountComparison
    prescriptions_created: int
    lab_orders_created: int


class DailyRevenue(BaseModel):
    date: date
    amount: Decimal


class RevenueReport(BaseModel):
    current_amount: Decimal
    previous_amount: Decimal
    change_percentage: Decimal | None
    change_status: ChangeStatus
    daily_revenue: list[DailyRevenue]


class FinancialSummary(BaseModel):
    total_invoices: int
    total_amount: Decimal
    paid_count: int
    paid_amount: Decimal
    unpaid_count: int
    unpaid_amount: Decimal


class ReportSummaryResponse(BaseModel):
    start_date: date
    end_date: date
    previous_start_date: date
    previous_end_date: date
    patients: CountComparison
    appointments: AppointmentsReport
    clinical_activity: ClinicalActivityReport
    revenue: RevenueReport
    financial_summary: FinancialSummary
