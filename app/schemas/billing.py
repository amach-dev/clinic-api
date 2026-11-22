from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.enums import BillingStatus


class BillingCreate(BaseModel):

    visit_id: int = Field(gt=0)

    amount: Decimal = Field(
        gt=0,
        max_digits=12,
        decimal_places=2
    )


class BillingUpdate(BaseModel):

    amount: Decimal = Field(
        gt=0,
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
    appointment_date: date
    reason: str | None


class BillingListResponse(BaseModel):

    items: list[BillingListItem]
    total_count: int
    page: int
    limit: int
    total_unpaid: int


class BillingSummaryResponse(BaseModel):

    total_count: int
    total_amount: Decimal
    paid_count: int
    paid_amount: Decimal
    unpaid_count: int
    unpaid_amount: Decimal