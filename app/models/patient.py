from datetime import date, datetime

from sqlalchemy import (
    String,
    Integer,
    Date,
    DateTime,
    Enum as SQLAlchemyEnum,
    func
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.enums import Gender


class Patient(Base):

    __tablename__ = "patients"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    first_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    last_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    phone: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True
    )

    birth_date: Mapped[date] = mapped_column(
        Date,
        nullable=False
    )

    gender: Mapped[Gender] = mapped_column(
        SQLAlchemyEnum(
            Gender,
            name="patient_gender",
            native_enum=False,
            length=1,
            values_callable=lambda enum_cls: [
                item.value for item in enum_cls
            ],
            create_constraint=True
        ),
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.now()
    )

    appointments: Mapped[list["Appointment"]] = relationship(
        back_populates="patient",
        passive_deletes="all"
    )