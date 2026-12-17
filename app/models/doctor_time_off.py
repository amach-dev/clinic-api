from datetime import date, datetime

from sqlalchemy import (
    Integer,
    String,
    Date,
    DateTime,
    ForeignKey,
    CheckConstraint,
    func,
)

from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class DoctorTimeOff(Base):

    __tablename__ = "doctor_time_off"

    __table_args__ = (
        CheckConstraint(
            "start_at <= end_at",
            name="ck_doctor_time_off_period"
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    doctor_id: Mapped[int] = mapped_column(
        ForeignKey("doctors.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    start_at: Mapped[date] = mapped_column(
        Date,
        nullable=False
    )

    end_at: Mapped[date] = mapped_column(
        Date,
        nullable=False
    )

    reason: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.now()
    )

    doctor: Mapped["Doctor"] = relationship(
        back_populates="time_offs"
    )