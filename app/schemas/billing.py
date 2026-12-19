from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.enums import BillingStatus


class BillingCreate(BaseModel):

    visit_id: int = Field(gt=0)

    amount: Decimal = Field(
        ge=0,
        max_digits=12,
        decimal_places=2
    )


class BillingUpdate(BaseModel):

    amount: Decimal = Field(
        ge=0,
        max_digits=12,
        decimal_places=2
    )

    @model_validator(mode="after")
    def validate_update(self):

        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")

        return self


class BillingResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    visit_id: int
    amount: Decimal
    status: BillingStatus
    created_at: datetime
    updated_at: datetime | None
    paid_at: datetime | None


class BillingListItem(BillingResponse):

    patient_id: int
    first_name: str
    last_name: str
    appointment_id: int
    doctor_name: str | None = None
    visit_created_at: datetime


class BillingListResponse(BaseModel):

    items: list[BillingListItem]
    total_count: int
    page: int
    limit: int