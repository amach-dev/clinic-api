from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.lab_order import LabOrder
from app.schemas.lab_order import LabOrderCreate, LabOrderUpdate


class LabOrderRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, order_data: LabOrderCreate) -> LabOrder:

        order = LabOrder(**order_data.model_dump())

        self.db.add(order)
        self.db.flush()

        return order

    def get_by_id(self, order_id: int) -> LabOrder | None:

        return self.db.get(LabOrder, order_id)

    def get_by_visit(self, visit_id: int) -> list[LabOrder]:

        statement = (
            select(LabOrder)
            .where(LabOrder.visit_id == visit_id)
            .order_by(LabOrder.id)
        )

        return list(self.db.scalars(statement).all())

    def get_all(
        self,
        skip: int = 0,
        limit: int = 10
    ) -> list[LabOrder]:

        statement = (
            select(LabOrder)
            .order_by(LabOrder.id.desc())
            .offset(skip)
            .limit(limit)
        )

        return list(self.db.scalars(statement).all())

    def update(
        self,
        order_id: int,
        order_data: LabOrderUpdate
    ) -> LabOrder | None:

        order = self.get_by_id(order_id)

        if order is None:
            return None

        update_data = order_data.model_dump(
            exclude_unset=True
        )

        try:
            for field, value in update_data.items():
                setattr(order, field, value)

            self.db.commit()
            self.db.refresh(order)

        except Exception:
            self.db.rollback()
            raise

        return order