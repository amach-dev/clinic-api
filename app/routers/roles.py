from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.dependencies import get_role_service, require_permission
from app.enums import PermissionKey
from app.schemas.role import RoleResponse
from app.services.role_service import RoleService


router = APIRouter(
    prefix="/roles",
    tags=["Roles"],
)


@router.get(
    "/",
    response_model=list[RoleResponse],
    dependencies=[Depends(require_permission(PermissionKey.USERS_VIEW.value))],
)
def get_roles(
    service: Annotated[RoleService, Depends(get_role_service)],
) -> list[RoleResponse]:
    return service.get_roles()


@router.get(
    "/{role_id}",
    response_model=RoleResponse,
    dependencies=[Depends(require_permission(PermissionKey.USERS_VIEW.value))],
)
def get_role(
    role_id: int,
    service: Annotated[RoleService, Depends(get_role_service)],
) -> RoleResponse:
    role = service.get_role(role_id)

    if role is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Role not found",
        )

    return role