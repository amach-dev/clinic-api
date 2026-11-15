from datetime import date

from pydantic import BaseModel, ConfigDict

from app.enums import Gender
from app.schemas.appointment import AppointmentResponse
from app.schemas.billing import BillingResponse
from app.schemas.lab_order import LabOrderResponse
from app.schemas.prescription import PrescriptionResponse
from app.schemas.visit import VisitResponse


class AppointmentDetailsPatient(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    first_name: str
    last_name: str
    phone: str | None
    birth_date: date
    gender: Gender


class AppointmentDetailsResponse(BaseModel):

    appointment: AppointmentResponse
    patient: AppointmentDetailsPatient
    visit: VisitResponse | None
    prescriptions: list[PrescriptionResponse]
    lab_orders: list[LabOrderResponse]
    billing: BillingResponse | None
