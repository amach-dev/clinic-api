from decimal import Decimal

from pydantic import BaseModel, Field

from app.schemas.appointment import AppointmentResponse
from app.schemas.visit import VisitResponse
from app.schemas.prescription import PrescriptionResponse
from app.schemas.lab_order import LabOrderResponse
from app.schemas.billing import BillingResponse

class PrescriptionInput(BaseModel):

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


class LabOrderInput(BaseModel):

    test_name: str = Field(
        min_length=1,
        max_length=255
    )

    instructions: str | None = None


class BillingInput(BaseModel):

    amount: Decimal = Field(
        gt=0,
        max_digits=12,
        decimal_places=2
    )


class AppointmentCompletionRequest(BaseModel):

    diagnosis: str = Field(min_length=1)

    notes: str | None = None

    prescriptions: list[PrescriptionInput] = Field(
        default_factory=list
    )

    lab_orders: list[LabOrderInput] = Field(
        default_factory=list
    )

    billing: BillingInput

class AppointmentCompletionResponse(BaseModel):

    appointment: AppointmentResponse

    visit: VisitResponse

    prescriptions: list[PrescriptionResponse]

    lab_orders: list[LabOrderResponse]

    billing: BillingResponse