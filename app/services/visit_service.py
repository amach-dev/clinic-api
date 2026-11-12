from app.repositories.visit_repository import VisitRepository
from app.schemas.visit import VisitUpdate


class VisitService:

    def __init__(self, repository: VisitRepository):
        self.repository = repository

    def get_visit(self, visit_id: int):

        return self.repository.get_by_id(visit_id)

    def get_visit_by_appointment(self, appointment_id: int):

        return self.repository.get_by_appointment(appointment_id)

    def get_visits(self, skip: int = 0, limit: int = 10):

        return self.repository.get_all(skip, limit)

    def update_visit(
        self,
        visit_id: int,
        visit_data: VisitUpdate
    ):

        return self.repository.update(
            visit_id,
            visit_data
        )