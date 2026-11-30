from datetime import datetime

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.orm import Session

from app.core.initial_data import PERMISSIONS
from app.models.permission import Permission
from app.models.role_permission import role_permissions
from app.models.user import User
from app.models.user_permission_override import UserPermissionOverride
from app.models.notification import Notification


class NotificationRepository:

    def __init__(self, db: Session):
        self.db = db

    def create_many(
        self,
        notifications: list[Notification],
    ) -> list[Notification]:

        if not notifications:
            return []

        self.db.add_all(notifications)
        self.db.flush()

        return notifications

    def get_by_id(
        self,
        notification_id: int,
        recipient_user_id: int,
    ) -> Notification | None:

        statement = select(Notification).where(
            Notification.id == notification_id,
            Notification.recipient_user_id == recipient_user_id,
        )
        return self.db.scalar(statement)

    def get_user_notifications(
        self,
        recipient_user_id: int,
        skip: int = 0,
        limit: int = 20,
    ) -> tuple[list[Notification], int]:

        filters = [Notification.recipient_user_id == recipient_user_id]
        count_statement = (
            select(func.count(Notification.id))
            .where(*filters)
        )
        total_count = self.db.scalar(count_statement) or 0

        statement = (
            select(Notification)
            .where(*filters)
            .order_by(
                Notification.created_at.desc(),
                Notification.id.desc(),
            )
            .offset(skip)
            .limit(limit)
        )
        notifications = list(self.db.scalars(statement).all())

        return notifications, total_count

    def get_unread_count(self, recipient_user_id: int) -> int:

        statement = (
            select(func.count(Notification.id))
            .where(
                Notification.recipient_user_id == recipient_user_id,
                Notification.is_read.is_(False),
            )
        )

        return self.db.scalar(statement) or 0

    def mark_as_read(
        self,
        notification: Notification,
    ) -> Notification:

        if not notification.is_read:
            notification.is_read = True
            notification.read_at = datetime.now()

        return notification

    def mark_all_as_read(self, recipient_user_id: int) -> int:

        statement = (
            update(Notification)
            .where(
                Notification.recipient_user_id == recipient_user_id,
                Notification.is_read.is_(False),
            )
            .values(
                is_read=True,
                read_at=datetime.now(),
            )
        )
        result = self.db.execute(statement)
        return result.rowcount

    def get_user_ids_with_permission(
        self,
        permission_key: str,
        exclude_user_id: int | None = None,
    ) -> list[int]:

        if permission_key not in PERMISSIONS:
            return []

        statement = (
            select(User.id)
            .join(Permission, Permission.key == permission_key)
            .outerjoin(
                role_permissions,
                and_(
                    role_permissions.c.permission_id == Permission.id,
                    role_permissions.c.role_id == User.role_id,
                ),
            )
            .outerjoin(
                UserPermissionOverride,
                and_(
                    UserPermissionOverride.permission_id == Permission.id,
                    UserPermissionOverride.user_id == User.id,
                ),
            )
            .where(
                User.is_active.is_(True),
                Permission.key.in_(PERMISSIONS),
                or_(
                    UserPermissionOverride.is_allowed.is_(True),
                    and_(
                        UserPermissionOverride.permission_id.is_(None),
                        role_permissions.c.permission_id.is_not(None),
                    ),
                ),
            )
        )
        if exclude_user_id is not None:
            statement = statement.where(User.id != exclude_user_id)

        return list(self.db.scalars(statement).all())