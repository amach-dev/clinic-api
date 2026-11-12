from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.prescription import Prescription
from app.schemas.prescription import PrescriptionCreate, PrescriptionUpdate


class PrescriptionRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, prescription_data: PrescriptionCreate) -> Prescription:

        prescription = Prescription(
            **prescription_data.model_dump()
        )

        self.db.add(prescription)
        self.db.flush()

        return prescription

    def get_by_id(self, prescription_id: int) -> Prescription | None:

        return self.db.get(Prescription, prescription_id)

    def get_by_visit(self, visit_id: int) -> list[Prescription]:

        statement = (
            select(Prescription)
            .where(Prescription.visit_id == visit_id)
            .order_by(Prescription.id)
        )

        return list(self.db.scalars(statement).all())

    def get_all(
        self,
        skip: int = 0,
        limit: int = 10
    ) -> list[Prescription]:

        statement = (
            select(Prescription)
            .order_by(Prescription.id.desc())
            .offset(skip)
            .limit(limit)
        )

        return list(self.db.scalars(statement).all())

    def update(
        self,
        prescription_id: int,
        prescription_data: PrescriptionUpdate
    ) -> Prescription | None:

        prescription = self.get_by_id(prescription_id)

        if prescription is None:
            return None

        update_data = prescription_data.model_dump(
            exclude_unset=True
        )

        try:
            for field, value in update_data.items():
                setattr(prescription, field, value)

            self.db.commit()
            self.db.refresh(prescription)

        except Exception:
            self.db.rollback()
            raise

        return prescription