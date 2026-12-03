from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)

from app.core.websocket_manager import websocket_manager
from app.enums import PermissionKey, RealtimeEntity, RealtimeEvent
from app.models.user import User

from app.schemas.notification import (
    NotificationResponse,
    NotificationListResponse,
    NotificationUnreadCountResponse,
    NotificationMarkAllReadResponse,
)

from app.services.notification_service import NotificationService

from app.dependencies import (
    get_notification_service,
    get_pagination,
    get_current_user,
    require_permission,
)


router = APIRouter(
    prefix="/notifications",
    tags=["Notifications"],
)


# Get user notifications
@router.get(
    "/",
    response_model=NotificationListResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.NOTIFICATIONS_VIEW.value))
    ],
)
def get_notifications(
    pagination: Annotated[dict, Depends(get_pagination)],
    service: Annotated[
        NotificationService,
        Depends(get_notification_service),
    ],
    current_user: Annotated[
        User,
        Depends(get_current_user),
    ],
):
    return service.get_user_notifications(
        recipient_user_id=current_user.id,
        page=pagination["page"],
        limit=pagination["limit"],
    )


# Get unread notifications count
@router.get(
    "/unread-count",
    response_model=NotificationUnreadCountResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.NOTIFICATIONS_VIEW.value))
    ],
)
def get_unread_count(
    service: Annotated[
        NotificationService,
        Depends(get_notification_service),
    ],
    current_user: Annotated[
        User,
        Depends(get_current_user),
    ],
):
    count = service.get_unread_count(
        recipient_user_id=current_user.id,
    )

    return {
        "unread_count": count,
    }


# Mark all notifications as read
@router.patch(
    "/read-all",
    response_model=NotificationMarkAllReadResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.NOTIFICATIONS_VIEW.value))
    ],
)
def mark_all_as_read(
    service: Annotated[
        NotificationService,
        Depends(get_notification_service),
    ],
    current_user: Annotated[
        User,
        Depends(get_current_user),
    ],
):
    updated_count = service.mark_all_as_read(
        recipient_user_id=current_user.id,
    )

    if updated_count:
        websocket_manager.publish_to_user(
            current_user.id,
            {
                "type": RealtimeEvent.NOTIFICATIONS_READ_ALL.value,
                "entity": RealtimeEntity.NOTIFICATIONS.value,
                "entity_id": None,
            },
        )

    return {
        "updated_count": updated_count,
    }


# Mark one notification as read
@router.patch(
    "/{notification_id}/read",
    response_model=NotificationResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.NOTIFICATIONS_VIEW.value))
    ],
)
def mark_as_read(
    notification_id: int,
    service: Annotated[
        NotificationService,
        Depends(get_notification_service),
    ],
    current_user: Annotated[
        User,
        Depends(get_current_user),
    ],
):
    notification = service.mark_as_read(
        notification_id=notification_id,
        recipient_user_id=current_user.id,
    )

    if notification is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found",
        )

    websocket_manager.publish_to_user(
        current_user.id,
        {
            "type": RealtimeEvent.NOTIFICATIONS_UPDATED.value,
            "entity": RealtimeEntity.NOTIFICATIONS.value,
            "entity_id": notification.id,
        },
    )

    return notification