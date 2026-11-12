from datetime import datetime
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
    updated_at: datetime
    paid_at: datetime | None