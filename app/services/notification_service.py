from copy import deepcopy
from typing import Any

from sqlalchemy.orm import Session

from app.core.websocket_manager import websocket_manager
from app.enums import PermissionKey, RealtimeEntity, RealtimeEvent
from app.models.notification import Notification
from app.models.user import User
from app.repositories.notification_repository import NotificationRepository


SYSTEM_NOTIFICATION_PERMISSION = PermissionKey.NOTIFICATIONS_VIEW.value


class NotificationService:

    def __init__(self, db: Session):
        self.db = db
        self.notification_repository = NotificationRepository(db)

    # Get user notifications with pagination
    def get_user_notifications(
        self,
        recipient_user_id: int,
        page: int = 1,
        limit: int = 20,
    ) -> dict:

        skip = (page - 1) * limit

        items, total_count = (
            self.notification_repository.get_user_notifications(
                recipient_user_id=recipient_user_id,
                skip=skip,
                limit=limit,
            )
        )

        return {
            "items": items,
            "total_count": total_count,
            "page": page,
            "limit": limit,
        }

    # Get unread notifications count
    def get_unread_count(
        self,
        recipient_user_id: int,
    ) -> int:

        return self.notification_repository.get_unread_count(
            recipient_user_id=recipient_user_id
        )

    # Mark one notification as read
    def mark_as_read(
        self,
        notification_id: int,
        recipient_user_id: int,
    ) -> Notification | None:

        try:
            notification = self.notification_repository.get_by_id(
                notification_id=notification_id,
                recipient_user_id=recipient_user_id,
            )

            if notification is None:
                return None

            if not notification.is_read:
                self.notification_repository.mark_as_read(notification)

                self.db.commit()
                self.db.refresh(notification)

            return notification

        except Exception:
            self.db.rollback()
            raise

    # Mark all user notifications as read
    def mark_all_as_read(
        self,
        recipient_user_id: int,
    ) -> int:

        try:
            updated_count = (
                self.notification_repository.mark_all_as_read(
                    recipient_user_id=recipient_user_id
                )
            )

            self.db.commit()

            return updated_count

        except Exception:
            self.db.rollback()
            raise

    # Create system notification for authorized users
    def notify_system(
        self,
        event_key: str,
        severity: str = "warning",
        actor_user_id: int | None = None,
        data: dict[str, Any] | None = None,
    ) -> int:

        notification_data = deepcopy(data) if data is not None else {}

        if actor_user_id is not None:
            actor = self.db.get(User, actor_user_id)
            if actor is not None:
                notification_data["actor_full_name"] = actor.display_name

        recipient_ids = (
            self.notification_repository.get_user_ids_with_permission(
                permission_key=SYSTEM_NOTIFICATION_PERMISSION,
            )
        )

        if not recipient_ids:
            return 0

        notifications = [
            Notification(
                recipient_user_id=user_id,
                actor_user_id=actor_user_id,
                event_key=event_key,
                severity=severity,
                data=deepcopy(notification_data),
            )
            for user_id in recipient_ids
        ]

        try:
            self.notification_repository.create_many(notifications)
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

        for notification in notifications:
            websocket_manager.publish_to_user(
                notification.recipient_user_id,
                {
                    "type": RealtimeEvent.NOTIFICATIONS_CREATED.value,
                    "entity": RealtimeEntity.NOTIFICATIONS.value,
                    "entity_id": notification.id,
                },
            )

        return len(notifications)