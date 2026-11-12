from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.visit import Visit
from app.schemas.visit import VisitCreate, VisitUpdate


class VisitRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, visit_data: VisitCreate) -> Visit:

        visit = Visit(**visit_data.model_dump())

        self.db.add(visit)
        self.db.flush()

        return visit

    def get_by_id(self, visit_id: int) -> Visit | None:

        return self.db.get(Visit, visit_id)

    def get_by_appointment(
        self,
        appointment_id: int
    ) -> Visit | None:

        statement = select(Visit).where(
            Visit.appointment_id == appointment_id
        )

        return self.db.scalar(statement)

    def get_all(
        self,
        skip: int = 0,
        limit: int = 10
    ) -> list[Visit]:

        statement = (
            select(Visit)
            .order_by(Visit.id.desc())
            .offset(skip)
            .limit(limit)
        )

        return list(self.db.scalars(statement).all())

    def update(
        self,
        visit_id: int,
        visit_data: VisitUpdate
    ) -> Visit | None:

        visit = self.get_by_id(visit_id)

        if visit is None:
            return None

        update_data = visit_data.model_dump(
            exclude_unset=True
        )
        try:
            for field, value in update_data.items():
                setattr(visit, field, value)

            self.db.commit()
            self.db.refresh(visit)
        except Exception:
            self.db.rollback()
            raise

        return visit