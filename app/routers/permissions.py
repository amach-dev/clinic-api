from typing import Annotated

from fastapi import APIRouter, Depends
from app.dependencies import get_permission_service, require_permission
from app.enums import PermissionKey
from app.schemas.permission import PermissionCatalogResponse
from app.services.permission_service import PermissionService


router = APIRouter(
    prefix="/permissions",
    tags=["Permissions"],
)


@router.get(
    "/",
    response_model=PermissionCatalogResponse,
    dependencies=[Depends(require_permission(PermissionKey.PERMISSIONS_MANAGE.value))],
)
def get_permissions(
    service: Annotated[PermissionService, Depends(get_permission_service)],
) -> PermissionCatalogResponse:
    return service.get_catalog()
