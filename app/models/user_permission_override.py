from sqlalchemy import Integer, Boolean, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class UserPermissionOverride(Base):

    __tablename__ = "user_permission_overrides"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True
    )

    permission_id: Mapped[int] = mapped_column(
        ForeignKey("permissions.id", ondelete="CASCADE"),
        primary_key=True
    )

    is_allowed: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False
    )

    user: Mapped["User"] = relationship(
        back_populates="permission_overrides"
    )

    permission: Mapped["Permission"] = relationship(
        back_populates="user_overrides"
    )