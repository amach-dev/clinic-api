from datetime import datetime

from sqlalchemy import (
    Integer,
    String,
    Boolean,
    DateTime,
    ForeignKey,
    func,
    text,
)

from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Doctor(Base):

    __tablename__ = "doctors"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    # Optional link to the login account
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        unique=True,
        index=True
    )

    full_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False
    )

    specialization: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True
    )

    license_number: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
        unique=True
    )

    phone: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True
    )



    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("1")
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.now()
    )

    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True,
        default=None,
        onupdate=func.now()
    )

    # Relationships

    user: Mapped["User | None"] = relationship(
        back_populates="doctor"
    )

    appointments: Mapped[list["Appointment"]] = relationship(
        back_populates="doctor"
    )

    time_offs: Mapped[list["DoctorTimeOff"]] = relationship(
        back_populates="doctor",
        cascade="all, delete-orphan"
    )