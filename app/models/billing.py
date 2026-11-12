from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Integer,
    Numeric,
    DateTime,
    ForeignKey,
    Enum as SQLAlchemyEnum,
    func,
    text
)

from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.enums import BillingStatus


class Billing(Base):

    __tablename__ = "billing"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    visit_id: Mapped[int] = mapped_column(
        ForeignKey("visits.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True
    )

    amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False
    )

    status: Mapped[BillingStatus] = mapped_column(
        SQLAlchemyEnum(
            BillingStatus,
            name="billing_status",
            values_callable=lambda enum_cls: [
                item.value for item in enum_cls
            ]
        ),
        nullable=False,
        default=BillingStatus.UNPAID,
        server_default=text("'unpaid'")
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.now()
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.now(),
        onupdate=func.now()
    )

    paid_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True
    )

    visit: Mapped["Visit"] = relationship(
        back_populates="billing"
    )