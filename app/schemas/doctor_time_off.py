from datetime import date, datetime

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


class DoctorTimeOffCreate(BaseModel):

    start_at: date

    end_at: date

    reason: str | None = Field(
        default=None,
        max_length=255
    )

    @model_validator(mode="after")
    def validate_period(self):
        if self.start_at > self.end_at:
            raise ValueError(
                "End date must be on or after start date"
            )

        return self


class DoctorTimeOffUpdate(BaseModel):

    start_at: date | None = None

    end_at: date | None = None

    reason: str | None = Field(
        default=None,
        max_length=255
    )

    @model_validator(mode="after")
    def validate_update(self):

        if not self.model_fields_set:
            raise ValueError(
                "At least one field must be provided"
            )

        for field in {"start_at", "end_at"}:
            if (
                field in self.model_fields_set
                and getattr(self, field) is None
            ):
                raise ValueError(
                    f"{field} cannot be null"
                )

        return self


class DoctorTimeOffResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    doctor_id: int

    start_at: date
    end_at: date

    reason: str | None
    created_at: datetime


class DoctorTimeOffDoctorInfo(BaseModel):
    id: int
    full_name: str
    specialization: str
    phone: str | None
    license_number: str | None


class DoctorTimeOffWithDoctorResponse(DoctorTimeOffResponse):
    doctor: DoctorTimeOffDoctorInfo


class DoctorTimeOffListResponse(BaseModel):
    items: list[DoctorTimeOffWithDoctorResponse]
    total_count: int
    page: int
    limit: int