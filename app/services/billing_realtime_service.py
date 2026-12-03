from app.core.websocket_manager import websocket_manager
from app.enums import PermissionKey, RealtimeEntity, RealtimeEvent
from app.repositories.notification_repository import NotificationRepository


class BillingRealtimeService:
    def __init__(self, notification_repository: NotificationRepository):
        self.notification_repository = notification_repository

    def publish_paid(
        self,
        billing_id: int,
        payer_user_id: int,
    ) -> None:
        recipient_user_ids = (
            self.notification_repository.get_user_ids_with_permission(
                permission_key=PermissionKey.BILLING_VIEW.value,
                exclude_user_id=payer_user_id,
            )
        )

        event = {
            "type": RealtimeEvent.BILLINGS_PAY.value,
            "entity": RealtimeEntity.BILLINGS.value,
            "entity_id": billing_id,
        }
        for recipient_user_id in recipient_user_ids:
            websocket_manager.publish_to_user(
                recipient_user_id,
                event,
            )
