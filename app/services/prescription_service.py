from app.repositories.prescription_repository import PrescriptionRepository
from app.schemas.prescription import PrescriptionUpdate


class PrescriptionService:

    def __init__(self, repository: PrescriptionRepository):
        self.repository = repository

    def get_prescription(self, prescription_id: int):
        return self.repository.get_by_id(prescription_id)

    def get_visit_prescriptions(self, visit_id: int):
        return self.repository.get_by_visit(visit_id)

    def get_prescriptions(self, skip: int = 0, limit: int = 10):
        return self.repository.get_all(skip, limit)

    def update_prescription(
        self,
        prescription_id: int,
        prescription_data: PrescriptionUpdate
    ):
        return self.repository.update(
            prescription_id,
            prescription_data
        )