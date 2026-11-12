from datetime import date, datetime, time
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field, model_validator


from app.enums import Gender, AppointmentStatus, BillingStatus

class PatientCreate(BaseModel):

    first_name: str = Field(
        min_length=2,
        max_length=100
    )

    last_name: str = Field(
        min_length=2,
        max_length=100
    )

    phone: str | None = Field(
        default=None,
        min_length=8,
        max_length=20
    )

    birth_date: date

    gender: Gender


from pydantic import model_validator


class PatientUpdate(BaseModel):

    first_name: str | None = Field(
        default=None,
        min_length=2,
        max_length=100
    )

    last_name: str | None = Field(
        default=None,
        min_length=2,
        max_length=100
    )

    phone: str | None = Field(
        default=None,
        min_length=8,
        max_length=20
    )

    birth_date: date | None = None

    gender: Gender | None = None

    @model_validator(mode="after")
    def validate_update(self):

        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")

        required_fields = {
            "first_name",
            "last_name",
            "birth_date",
            "gender"
        }

        for field in required_fields:
            if (
                field in self.model_fields_set
                and getattr(self, field) is None
            ):
                raise ValueError(f"{field} cannot be null")

        return self

class PatientResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    first_name: str
    last_name: str
    phone: str | None
    birth_date: date
    gender: Gender
    created_at: datetime



class PatientListItem(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    first_name: str
    last_name: str
    phone: str | None
    birth_date: date
    gender: Gender
    created_at: datetime
    balance: Decimal


class PatientListResponse(BaseModel):

    items: list[PatientListItem]
    total_count: int
    page: int
    limit: int

class PatientOptionResponse(BaseModel):
    id: int
    first_name: str
    last_name: str


class PatientNextAppointment(BaseModel):

    id: int
    appointment_date: date
    appointment_time: time
    status: AppointmentStatus
    model_config = ConfigDict(from_attributes=True)


class PatientStatistics(BaseModel):

    appointments_count: int
    visits_count: int

    last_visit_at: datetime | None

    next_appointment: PatientNextAppointment | None

    balance: Decimal


class PatientVisitHistory(BaseModel):

    id: int
    appointment_id: int
    appointment_date: date
    reason: str | None

    diagnosis: str
    notes: str | None
    created_at: datetime


class PatientBillingHistory(BaseModel):

    id: int
    visit_id: int
    appointment_date: date
    reason: str | None

    amount: Decimal
    status: BillingStatus
    created_at: datetime
    paid_at: datetime | None


class PatientProfileResponse(BaseModel):

    patient: PatientResponse

    statistics: PatientStatistics

    visits: list[PatientVisitHistory]

    billings: list[PatientBillingHistory]