from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    status,
)

from app.core.websocket_manager import websocket_manager
from app.enums import PermissionKey, RealtimeEntity, RealtimeEvent
from app.schemas.setting import (
    SettingResponse,
    SettingUpdate,
    SettingUpdateMany,
)
from app.services.setting_service import (
    DuplicateSettingKeyError,
    SettingNotFoundError,
    InvalidSettingValueError,
    SettingService,
)
from app.dependencies import (
    get_setting_service,
    get_current_user,
    require_permission,
)


router = APIRouter(
    prefix="/settings",
    tags=["Settings"]
)


@router.get(
    "/",
    response_model=list[SettingResponse],
    dependencies=[
        Depends(get_current_user)
    ]
)
def get_settings(
    service: Annotated[
        SettingService,
        Depends(get_setting_service)
    ]
):
    return service.get_settings()


@router.get(
    "/{key}",
    response_model=SettingResponse,
    dependencies=[
        Depends(get_current_user)
    ]
)
def get_setting(
    key: str,
    service: Annotated[
        SettingService,
        Depends(get_setting_service)
    ]
):
    setting = service.get_setting(key)

    if setting is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Setting not found"
        )

    return setting


@router.patch(
    "/",
    response_model=list[SettingResponse],
    dependencies=[
        Depends(require_permission(PermissionKey.SETTINGS_MANAGE.value))
    ]
)
def update_settings(
    settings_data: SettingUpdateMany,
    background_tasks: BackgroundTasks,
    service: Annotated[
        SettingService,
        Depends(get_setting_service)
    ]
):
    try:
        settings = service.update_many([
            (setting.key, setting.value)
            for setting in settings_data.settings
        ])
    except DuplicateSettingKeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc)
        ) from exc
    except SettingNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc)
        ) from exc
    except InvalidSettingValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc)
        ) from exc

    if settings:
        background_tasks.add_task(
            websocket_manager.broadcast,
            {
                "type": RealtimeEvent.SETTINGS_UPDATED.value,
                "entity": RealtimeEntity.SETTINGS.value,
                "entity_id": settings[0].id,
                "changed_keys": [setting.key for setting in settings],
            }
        )

    return settings


@router.patch(
    "/{key}",
    response_model=SettingResponse,
    dependencies=[
        Depends(require_permission(PermissionKey.SETTINGS_MANAGE.value))
    ]
)
def update_setting(
    key: str,
    setting_data: SettingUpdate,
    background_tasks: BackgroundTasks,
    service: Annotated[
        SettingService,
        Depends(get_setting_service)
    ]
):
    try:
        setting = service.update_setting(
            key,
            setting_data.value
        )
    except InvalidSettingValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc)
        ) from exc

    if setting is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Setting not found"
        )

    background_tasks.add_task(
        websocket_manager.broadcast,
        {
            "type": RealtimeEvent.SETTINGS_UPDATED.value,
            "entity": RealtimeEntity.SETTINGS.value,
            "entity_id": setting.id,
        }
    )

    return setting