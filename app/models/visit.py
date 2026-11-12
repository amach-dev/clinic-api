from datetime import datetime

from sqlalchemy import (
    Integer,
    Text,
    DateTime,
    ForeignKey,
    func
)

from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Visit(Base):

    __tablename__ = "visits"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    appointment_id: Mapped[int] = mapped_column(
        ForeignKey("appointments.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True
    )

    diagnosis: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    notes: Mapped[str | None] = mapped_column(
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

    appointment: Mapped["Appointment"] = relationship(
        back_populates="visit"
    )

    prescriptions: Mapped[list["Prescription"]] = relationship(
        back_populates="visit",
        passive_deletes="all"
    )

    lab_orders: Mapped[list["LabOrder"]] = relationship(
        back_populates="visit",
        passive_deletes="all"
    )

    billing: Mapped["Billing | None"] = relationship(
        back_populates="visit",
        passive_deletes="all"
    )