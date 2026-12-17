from datetime import datetime, time
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from app.enums import AppointmentStatus


class DashboardStats(BaseModel):
    total_patients: int
    today_appointments: int
    new_patients_this_month: int
    completed_visits_this_month: int


class DashboardDoctor(BaseModel):
    id: int
    full_name: str
    specialization: str


class DashboardAppointment(BaseModel):
    id: int
    patient_id: int
    appointment_time: time
    status: AppointmentStatus
    reason: str | None
    first_name: str
    last_name: str
    doctor: DashboardDoctor | None = None


class DashboardActivity(BaseModel):
    type: Literal["visit", "payment", "registered"]
    date: datetime
    first_name: str
    last_name: str
    diagnosis: str | None = None
    amount: Decimal | None = None


class DashboardSummaryResponse(BaseModel):
    stats: DashboardStats
    today_appointments: list[DashboardAppointment]
    recent_activity: list[DashboardActivity]
