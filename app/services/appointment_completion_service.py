from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified
from sqlalchemy import func

from app.enums import AppointmentStatus

from app.repositories.appointment_repository import AppointmentRepository
from app.repositories.visit_repository import VisitRepository
from app.repositories.prescription_repository import PrescriptionRepository
from app.repositories.lab_order_repository import LabOrderRepository
from app.repositories.billing_repository import BillingRepository

from app.schemas.visit import VisitCreate
from app.schemas.prescription import PrescriptionCreate
from app.schemas.lab_order import LabOrderCreate
from app.schemas.billing import BillingCreate
from app.schemas.appointment_completion import AppointmentCompletionRequest


class AppointmentCompletionService:

    def __init__(
        self,
        db: Session,
        appointment_repository: AppointmentRepository,
        visit_repository: VisitRepository,
        prescription_repository: PrescriptionRepository,
        lab_order_repository: LabOrderRepository,
        billing_repository: BillingRepository
    ):
        self.db = db
        self.appointment_repository = appointment_repository
        self.visit_repository = visit_repository
        self.prescription_repository = prescription_repository
        self.lab_order_repository = lab_order_repository
        self.billing_repository = billing_repository

    def complete_appointment(
        self,
        appointment_id: int,
        data: AppointmentCompletionRequest
    ):
        try:
            # 1. Lock appointment
            appointment = self.appointment_repository.get_by_id_for_update(
                appointment_id
            )

            if appointment is None:
                self.db.rollback()
                return None

            if appointment.status != AppointmentStatus.SCHEDULED:
                self.db.rollback()
                return False

            # 2. Create Visit
            visit = self.visit_repository.create(
                VisitCreate(
                    appointment_id=appointment_id,
                    diagnosis=data.diagnosis,
                    notes=data.notes
                )
            )

            # 3. Create Prescriptions
            prescriptions = []

            for item in data.prescriptions:
                prescription = self.prescription_repository.create(
                    PrescriptionCreate(
                        visit_id=visit.id,
                        **item.model_dump()
                    )
                )

                prescriptions.append(prescription)

            # 4. Create Lab Orders
            lab_orders = []

            for item in data.lab_orders:
                lab_order = self.lab_order_repository.create(
                    LabOrderCreate(
                        visit_id=visit.id,
                        **item.model_dump()
                    )
                )

                lab_orders.append(lab_order)

            # 5. Create Billing
            billing = self.billing_repository.create(
                BillingCreate(
                    visit_id=visit.id,
                    amount=data.billing.amount
                )
            )

            # 6. Complete Appointment
            updated_at = appointment.updated_at
            appointment.status = AppointmentStatus.COMPLETED
            appointment.completed_at = func.now()
            appointment.updated_at = updated_at
            flag_modified(appointment, "updated_at")

            # Persist all changes in the current transaction
            self.db.flush()
            self.db.commit()

        except Exception:
            self.db.rollback()
            raise

        self.db.refresh(appointment)

        return {
            "appointment": appointment,
            "visit": visit,
            "prescriptions": prescriptions,
            "lab_orders": lab_orders,
            "billing": billing
        }