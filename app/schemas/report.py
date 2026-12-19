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


class DoctorPerformance(BaseModel):
    doctor_id: int
    doctor_name: str
    total_appointments: int
    scheduled: int
    completed: int
    cancelled: int
    no_show: int
    completion_rate: Decimal | None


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
    invoices_created_count: int
    invoices_created_amount: Decimal
    collected_count: int
    collected_amount: Decimal
    outstanding_count: int
    outstanding_amount: Decimal


class ReportSummaryResponse(BaseModel):
    start_date: date
    end_date: date
    previous_start_date: date
    previous_end_date: date
    patients: CountComparison
    appointments: AppointmentsReport
    visits: CountComparison
    doctor_performance: list[DoctorPerformance]
    revenue: RevenueReport
    financial_summary: FinancialSummary
