from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PrescriptionCreate(BaseModel):

    visit_id: int = Field(gt=0)

    medicine_name: str = Field(
        min_length=1,
        max_length=255
    )

    dosage: str | None = Field(
        default=None,
        max_length=100
    )

    frequency: str = Field(
        min_length=1,
        max_length=100
    )

    duration: str | None = Field(
        default=None,
        max_length=100
    )

    instructions: str | None = None

    quantity: int | None = Field(
        default=None,
        gt=0
    )


class PrescriptionUpdate(BaseModel):

    medicine_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=255
    )

    dosage: str | None = Field(
        default=None,
        max_length=100
    )

    frequency: str | None = Field(
        default=None,
        min_length=1,
        max_length=100
    )

    duration: str | None = Field(
        default=None,
        max_length=100
    )

    instructions: str | None = None

    quantity: int | None = Field(
        default=None,
        gt=0
    )

    @model_validator(mode="after")
    def validate_update(self):

        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")

        required_fields = {
            "medicine_name",
            "frequency"
        }

        for field in required_fields:
            if (
                field in self.model_fields_set
                and getattr(self, field) is None
            ):
                raise ValueError(f"{field} cannot be null")

        return self


class PrescriptionResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    visit_id: int
    medicine_name: str
    dosage: str | None
    frequency: str
    duration: str | None
    instructions: str | None
    quantity: int | None
    created_at: datetime
    updated_at: datetime | None