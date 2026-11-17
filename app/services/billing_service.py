from datetime import date
from decimal import Decimal

from app.repositories.billing_repository import BillingRepository
from app.schemas.billing import BillingUpdate

from app.enums import BillingStatus

class BillingService:

    def __init__(self, repository: BillingRepository):
        self.repository = repository

    def get_billing(self, billing_id: int):
        return self.repository.get_by_id(billing_id)

    def get_visit_billing(self, visit_id: int):
        return self.repository.get_by_visit(visit_id)

    def get_billings(
        self,
        search: str | None,
        status: str,
        date_from: date | None,
        date_to: date | None,
        page: int,
        limit: int
    ) -> tuple[list[dict[str, object]], int, int]:
        return self.repository.get_all(
            search,
            status,
            date_from,
            date_to,
            page,
            limit
        )

    def get_summary(
        self,
        date_from: date | None,
        date_to: date | None
    ) -> dict[str, int | Decimal]:
        return self.repository.get_summary(date_from, date_to)

    def get_unpaid_count(self) -> int:
        return self.repository.get_unpaid_count()

    def update_billing(
        self,
        billing_id: int,
        billing_data: BillingUpdate
    ):
        return self.repository.update(billing_id, billing_data)

    def pay_billing(self, billing_id: int):

        billing = self.repository.get_by_id(billing_id)

        if billing is None:
            return None

        if billing.status != BillingStatus.UNPAID:
            return False

        updated = self.repository.mark_as_paid(billing_id)

        if not updated:
            return False

        return self.repository.get_by_id(billing_id)