from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.schemas.setting import SettingResponse, SettingUpdate
from app.services.setting_service import SettingService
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