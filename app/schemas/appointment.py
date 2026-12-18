from datetime import date, time, datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.enums import AppointmentStatus


class AppointmentCreate(BaseModel):

    patient_id: int = Field(gt=0)
    doctor_id: int = Field(gt=0)

    appointment_date: date
    appointment_time: time

    reason: str | None = Field(
        default=None,
        max_length=255
    )

    notes: str | None = None


class AppointmentUpdate(BaseModel):

    doctor_id: int | None = Field(default=None, gt=0)

    appointment_date: date | None = None
    appointment_time: time | None = None

    reason: str | None = Field(
        default=None,
        max_length=255
    )

    notes: str | None = None

    @model_validator(mode="after")
    def validate_update(self):

        if not self.model_fields_set:
            raise ValueError(
                "At least one field must be provided"
            )

        non_nullable_fields = {
            "doctor_id",
            "appointment_date",
            "appointment_time",
        }

        for field in non_nullable_fields:
            if (
                field in self.model_fields_set
                and getattr(self, field) is None
            ):
                raise ValueError(
                    f"{field} cannot be null"
                )

        return self


class AppointmentDoctorInfo(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    specialization: str


class AppointmentResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    patient_id: int
    doctor_id: int
    doctor: AppointmentDoctorInfo
    doctor_name: str
    doctor_specialization: str
    appointment_date: date
    appointment_time: time

    status: AppointmentStatus

    reason: str | None
    notes: str | None

    created_at: datetime
    completed_at: datetime | None
    updated_at: datetime | None


class AppointmentPatientInfo(BaseModel):

    first_name: str
    last_name: str


class AppointmentListItem(AppointmentResponse):

    patient: AppointmentPatientInfo


class AppointmentListResponse(BaseModel):

    items: list[AppointmentListItem]
    total_count: int
    page: int
    limit: int