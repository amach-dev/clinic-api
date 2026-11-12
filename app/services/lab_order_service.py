from app.repositories.lab_order_repository import LabOrderRepository
from app.schemas.lab_order import LabOrderUpdate


class LabOrderService:

    def __init__(self, repository: LabOrderRepository):
        self.repository = repository

    def get_lab_order(self, order_id: int):
        return self.repository.get_by_id(order_id)

    def get_visit_lab_orders(self, visit_id: int):
        return self.repository.get_by_visit(visit_id)

    def get_lab_orders(self, skip: int = 0, limit: int = 10):
        return self.repository.get_all(skip, limit)

    def update_lab_order(
        self,
        order_id: int,
        order_data: LabOrderUpdate
    ):
        return self.repository.update(order_id, order_data)