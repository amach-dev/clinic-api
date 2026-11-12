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


class Prescription(Base):

    __tablename__ = "prescriptions"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    visit_id: Mapped[int] = mapped_column(
        ForeignKey("visits.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    medicine_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    dosage: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    frequency: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    duration: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    instructions: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    quantity: Mapped[int | None] = mapped_column(
        Integer,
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
        back_populates="prescriptions"
    )