from datetime import date, datetime, time
from decimal import Decimal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.enums import AppointmentStatus, BillingStatus


class DoctorCreate(BaseModel):

    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(
        min_length=2,
        max_length=150
    )

    specialization: str = Field(
        min_length=2,
        max_length=100
    )

    license_number: str | None = Field(
        default=None,
        max_length=100
    )

    phone: str | None = Field(
        default=None,
        max_length=20
    )

    @field_validator("full_name", "specialization", mode="before")
    @classmethod
    def strip_required_text(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("license_number", "phone", mode="before")
    @classmethod
    def normalize_optional_text(cls, value):
        if isinstance(value, str):
            return value.strip() or None
        return value

class DoctorUpdate(BaseModel):

    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(
        default=None,
        min_length=2,
        max_length=150
    )

    specialization: str | None = Field(
        default=None,
        min_length=2,
        max_length=100
    )

    license_number: str | None = Field(
        default=None,
        max_length=100
    )

    phone: str | None = Field(
        default=None,
        max_length=20
    )

    @field_validator("full_name", "specialization", mode="before")
    @classmethod
    def strip_required_text(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("license_number", "phone", mode="before")
    @classmethod
    def normalize_optional_text(cls, value):
        if isinstance(value, str):
            return value.strip() or None
        return value

    @model_validator(mode="after")
    def validate_update(self):

        if not self.model_fields_set:
            raise ValueError(
                "At least one field must be provided"
            )

        required_fields = {
            "full_name",
            "specialization",
        }

        for field in required_fields:
            if (
                field in self.model_fields_set
                and getattr(self, field) is None
            ):
                raise ValueError(
                    f"{field} cannot be null"
                )

        return self


class DoctorUserLinkUpdate(BaseModel):

    user_id: int | None = Field(gt=0)


class DoctorResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int | None

    full_name: str
    specialization: str

    license_number: str | None
    phone: str | None

    is_active: bool
    is_on_leave: bool

    created_at: datetime
    updated_at: datetime | None


class DoctorListResponse(BaseModel):

    items: list[DoctorResponse]
    total_count: int
    page: int
    limit: int


class DoctorOptionResponse(BaseModel):
    id: int
    full_name: str
    specialization: str
    is_on_leave: bool


class DoctorNextAppointment(BaseModel):
    id: int
    appointment_date: date
    appointment_time: time
    status: AppointmentStatus

    model_config = ConfigDict(from_attributes=True)


class DoctorStatistics(BaseModel):
    appointments_count: int
    visits_count: int
    last_visit_at: datetime | None
    next_appointment: DoctorNextAppointment | None
    balance: Decimal


class DoctorVisitHistory(BaseModel):
    id: int
    appointment_id: int
    appointment_date: date
    patient_id: int
    patient_name: str
    reason: str | None
    diagnosis: str
    notes: str | None
    created_at: datetime


class DoctorBillingHistory(BaseModel):
    id: int
    visit_id: int
    appointment_date: date
    patient_id: int
    patient_name: str
    reason: str | None
    amount: Decimal
    status: BillingStatus
    created_at: datetime
    paid_at: datetime | None


class DoctorProfileResponse(BaseModel):
    doctor: DoctorResponse
    statistics: DoctorStatistics
    visits: list[DoctorVisitHistory]
    billings: list[DoctorBillingHistory]
    
    
class DoctorStatusUpdate(BaseModel):

    is_active: bool