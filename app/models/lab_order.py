from datetime import datetime

from sqlalchemy import (
    Integer,
    String,
    Text,
    DateTime,
    ForeignKey,
    func
)

from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class LabOrder(Base):

    __tablename__ = "lab_orders"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    visit_id: Mapped[int] = mapped_column(
        ForeignKey("visits.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    test_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    instructions: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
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

    visit: Mapped["Visit"] = relationship(
        back_populates="lab_orders"
    )