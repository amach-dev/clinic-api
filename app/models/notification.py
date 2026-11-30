from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    func,
    text,
)

from app.db.base import Base


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(
        Integer,
        primary_key=True,
    )

    # Notification recipient
    recipient_user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    # User who triggered the event, if applicable
    actor_user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    # System event information
    event_key = Column(
        String(100),
        nullable=False,
    )

    severity = Column(
        String(20),
        nullable=False,
        default="info",
        server_default=text("'info'"),
    )

    # Additional event information
    data = Column(
        JSON,
        nullable=True,
    )

    # Reading status
    is_read = Column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("0"),
    )

    read_at = Column(
        DateTime,
        nullable=True,
    )

    # Creation timestamp
    created_at = Column(
        DateTime,
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        Index(
            "ix_notifications_recipient_created",
            "recipient_user_id",
            "created_at",
            "id",
        ),
        Index(
            "ix_notifications_recipient_read",
            "recipient_user_id",
            "is_read",
        ),
    )