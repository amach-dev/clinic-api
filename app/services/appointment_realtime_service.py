from app.core.websocket_manager import websocket_manager
from app.enums import PermissionKey, RealtimeEntity, RealtimeEvent
from app.repositories.notification_repository import NotificationRepository


class AppointmentRealtimeService:
    def __init__(self, notification_repository: NotificationRepository):
        self.notification_repository = notification_repository

    def publish_created(
        self,
        appointment_id: int,
        creator_user_id: int,
    ) -> None:
        self._publish_to_permission(
            permission_key=PermissionKey.APPOINTMENTS_VIEW.value,
            event_type=RealtimeEvent.APPOINTMENTS_CREATED,
            entity=RealtimeEntity.APPOINTMENTS,
            entity_id=appointment_id,
            creator_user_id=creator_user_id,
        )

    def publish_visit_created(
        self,
        visit_id: int,
        creator_user_id: int,
    ) -> None:
        self._publish_to_permission(
            permission_key=PermissionKey.VISITS_VIEW.value,
            event_type=RealtimeEvent.VISITS_CREATED,
            entity=RealtimeEntity.VISITS,
            entity_id=visit_id,
            creator_user_id=creator_user_id,
        )

    def _publish_to_permission(
        self,
        permission_key: str,
        event_type: RealtimeEvent,
        entity: RealtimeEntity,
        entity_id: int,
        creator_user_id: int,
    ) -> None:
        recipient_user_ids = (
            self.notification_repository.get_user_ids_with_permission(
                permission_key=permission_key,
                exclude_user_id=creator_user_id,
            )
        )

        event = {
            "type": event_type.value,
            "entity": entity.value,
            "entity_id": entity_id,
        }
        for recipient_user_id in recipient_user_ids:
            websocket_manager.publish_to_user(
                recipient_user_id,
                event,
            )
