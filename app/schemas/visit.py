from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class VisitCreate(BaseModel):

    appointment_id: int = Field(gt=0)

    diagnosis: str = Field(
        min_length=1
    )

    notes: str | None = None


class VisitUpdate(BaseModel):

    diagnosis: str | None = Field(
        default=None,
        min_length=1
    )

    notes: str | None = None

    @model_validator(mode="after")
    def validate_update(self):

        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")

        if "diagnosis" in self.model_fields_set:
            if self.diagnosis is None:
                raise ValueError("Diagnosis cannot be null")

        return self


class VisitResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    appointment_id: int
    diagnosis: str
    notes: str | None
    created_at: datetime
    updated_at: datetime | None