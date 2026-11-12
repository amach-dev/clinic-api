from sqlalchemy import select, update, func
from sqlalchemy.orm import Session

from app.models.billing import Billing
from app.schemas.billing import BillingCreate, BillingUpdate

from app.enums import BillingStatus

class BillingRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, billing_data: BillingCreate) -> Billing:

        billing = Billing(**billing_data.model_dump())

        self.db.add(billing)
        self.db.flush()

        return billing

    def get_by_id(self, billing_id: int) -> Billing | None:

        return self.db.get(Billing, billing_id)

    def get_by_visit(self, visit_id: int) -> Billing | None:

        statement = select(Billing).where(
            Billing.visit_id == visit_id
        )

        return self.db.scalar(statement)

    def get_all(
        self,
        skip: int = 0,
        limit: int = 10
    ) -> list[Billing]:

        statement = (
            select(Billing)
            .order_by(Billing.id.desc())
            .offset(skip)
            .limit(limit)
        )

        return list(self.db.scalars(statement).all())

    def update(
        self,
        billing_id: int,
        billing_data: BillingUpdate
    ) -> Billing | None:

        billing = self.get_by_id(billing_id)

        if billing is None:
            return None

        update_data = billing_data.model_dump(
            exclude_unset=True
        )

        try:
            for field, value in update_data.items():
                setattr(billing, field, value)

            self.db.commit()
            self.db.refresh(billing)

        except Exception:
            self.db.rollback()
            raise

        return billing

    def mark_as_paid(self, billing_id: int) -> bool:

        statement = (
            update(Billing)
            .where(
                Billing.id == billing_id,
                Billing.status == BillingStatus.UNPAID
            )
            .values(
                status=BillingStatus.PAID,
                paid_at=func.now(),
                updated_at=func.now()
            )
        )

        try:
            result = self.db.execute(statement)
            self.db.commit()

            return result.rowcount == 1

        except Exception:
            self.db.rollback()
            raise