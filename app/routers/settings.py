from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.schemas.setting import (
    SettingResponse,
    SettingUpdate,
    SettingUpdateMany,
)
from app.services.setting_service import (
    DuplicateSettingKeyError,
    SettingNotFoundError,
    SettingService,
)
from app.dependencies import (
    get_setting_service,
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
        Depends(require_permission("settings.view"))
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
        Depends(require_permission("settings.view"))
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
        Depends(require_permission("settings.manage"))
    ]
)
def update_settings(
    settings_data: SettingUpdateMany,
    service: Annotated[
        SettingService,
        Depends(get_setting_service)
    ]
):
    try:
        return service.update_many([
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


@router.patch(
    "/{key}",
    response_model=SettingResponse,
    dependencies=[
        Depends(require_permission("settings.manage"))
    ]
)
def update_setting(
    key: str,
    setting_data: SettingUpdate,
    service: Annotated[
        SettingService,
        Depends(get_setting_service)
    ]
):
    setting = service.update_setting(
        key,
        setting_data.value
    )

    if setting is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Setting not found"
        )

    return setting