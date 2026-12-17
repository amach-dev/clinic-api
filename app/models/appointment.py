from datetime import date, time, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Integer,
    Date,
    Time,
    DateTime,
    String,
    Text,
    ForeignKey,
    Enum as SQLAlchemyEnum,
    func,
    text
)

from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.enums import AppointmentStatus

if TYPE_CHECKING:
    from app.models.doctor import Doctor
    from app.models.patient import Patient
    from app.models.visit import Visit


class Appointment(Base):

    __tablename__ = "appointments"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    patient_id: Mapped[int] = mapped_column(
        ForeignKey("patients.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    doctor_id: Mapped[int | None] = mapped_column(
        ForeignKey("doctors.id", ondelete="RESTRICT"),
        nullable=True,
        index=True
    )
    appointment_time: Mapped[time] = mapped_column(
        Time,
        nullable=False
    )

    appointment_date: Mapped[date] = mapped_column(
        Date,
        nullable=False
    )

    status: Mapped[AppointmentStatus] = mapped_column(
        SQLAlchemyEnum(
            AppointmentStatus,
            name="appointment_status",
            values_callable=lambda enum_cls: [
                item.value for item in enum_cls
            ]
        ),
        nullable=False,
        default=AppointmentStatus.SCHEDULED,
        server_default=text("'Scheduled'")
    )

    reason: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True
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

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True
    )

    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
        default=None,
        onupdate=func.now()
    )

    patient: Mapped["Patient"] = relationship(
        back_populates="appointments"
    )

    visit: Mapped["Visit | None"] = relationship(
        back_populates="appointment"
    )
    
    doctor: Mapped["Doctor | None"] = relationship(
        back_populates="appointments"
    )

    @property
    def doctor_name(self) -> str | None:
        return self.doctor.full_name if self.doctor is not None else None

    @property
    def doctor_specialization(self) -> str | None:
        return (
            self.doctor.specialization
            if self.doctor is not None
            else None
        )