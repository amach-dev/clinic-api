from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Query,
    status,
)

from app.core.websocket_manager import websocket_manager
from app.enums import PermissionKey, RealtimeEntity, RealtimeEvent
from app.dependencies import (
    get_current_user,
    get_pagination,
    get_user_service,
    require_permission,
)

from app.models.user import User
from app.schemas.user import (
    UserCreate,
    UserListResponse,
    UserPermissionsResponse,
    UserPermissionsUpdate,
    UserResponse,
    UserStatusUpdate,
    UserUpdate,
    UserPasswordUpdate,
    UserProfileUpdate,
    UserOptionResponse,
)
from app.services.management_errors import (
    DuplicatePermissionKeysError,
    DuplicateUsernameError,
    LastActiveAdminError,
    PermissionNotFoundError,
    RoleNotFoundError,
)
from app.services.user_service import UserService


router = APIRouter(
    prefix="/users",
    tags=["Users"],
)


@router.get(
    "/",
    response_model=UserListResponse,
    dependencies=[Depends(require_permission(PermissionKey.USERS_VIEW.value))],
)
def get_users(
    pagination: Annotated[dict, Depends(get_pagination)],
    service: Annotated[UserService, Depends(get_user_service)],
) -> UserListResponse:
    return service.get_users(
        page=pagination["page"],
        limit=pagination["limit"],
    )


@router.get(
    "/option",
    response_model=list[UserOptionResponse],
    dependencies=[Depends(get_current_user)],
)
def get_user_options(
    service: Annotated[UserService, Depends(get_user_service)],
    search: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=50, ge=1, le=100),
) -> list[UserOptionResponse]:
    return service.get_user_options(
        search=search,
        limit=limit,
    )


@router.get(
    "/{user_id}",
    response_model=UserResponse,
    dependencies=[Depends(require_permission(PermissionKey.USERS_VIEW.value))],
)
def get_user(
    user_id: int,
    service: Annotated[UserService, Depends(get_user_service)],
) -> UserResponse:
    user = service.get_user(user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    return user


@router.post(
    "/",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission(PermissionKey.USERS_CREATE.value))],
)
def create_user(
    data: UserCreate,
    background_tasks: BackgroundTasks,
    service: Annotated[UserService, Depends(get_user_service)],
) -> UserResponse:
    try:
        user = service.create_user(data)
    except DuplicateUsernameError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username already exists",
        )
    except RoleNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Role not found",
        )

    background_tasks.add_task(
        websocket_manager.broadcast,
        {
            "type": RealtimeEvent.USERS_CREATED.value,
            "entity": RealtimeEntity.USERS.value,
            "entity_id": user.id,
        }
    )
    return user


@router.patch(
    "/me",
    response_model=UserResponse,
)
def update_my_profile(
    data: UserProfileUpdate,
    background_tasks: BackgroundTasks,
    current_user: Annotated[
        User,
        Depends(get_current_user),
    ],
    service: Annotated[
        UserService,
        Depends(get_user_service),
    ],
) -> UserResponse:
    try:
        user = service.update_profile(current_user.id, data)

    except DuplicateUsernameError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username already exists",
        )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    background_tasks.add_task(
        websocket_manager.broadcast,
        {
            "type": RealtimeEvent.USERS_UPDATED.value,
            "entity": RealtimeEntity.USERS.value,
            "entity_id": user.id,
        }
    )
    return user


@router.patch(
    "/{user_id}",
    response_model=UserResponse,
    dependencies=[Depends(require_permission(PermissionKey.USERS_EDIT.value))],
)
def update_user(
    user_id: int,
    data: UserUpdate,
    background_tasks: BackgroundTasks,
    service: Annotated[UserService, Depends(get_user_service)],
) -> UserResponse:
    try:
        user = service.update_user(user_id, data)
    except DuplicateUsernameError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username already exists",
        )
    except RoleNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Role not found",
        )
    except LastActiveAdminError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The last active Admin cannot lose the Admin role",
        )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    background_tasks.add_task(
        websocket_manager.broadcast,
        {
            "type": RealtimeEvent.USERS_UPDATED.value,
            "entity": RealtimeEntity.USERS.value,
            "entity_id": user.id,
        }
    )
    return user

@router.patch(
    "/me/password",
    response_model=UserResponse,
)
def update_my_password(
    data: UserPasswordUpdate,
    background_tasks: BackgroundTasks,
    current_user: Annotated[
        User,
        Depends(get_current_user),
    ],
    service: Annotated[
        UserService,
        Depends(get_user_service),
    ],
) -> UserResponse:
    user = service.update_password(current_user.id, data)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    background_tasks.add_task(
        websocket_manager.broadcast,
        {
            "type": RealtimeEvent.USERS_UPDATED.value,
            "entity": RealtimeEntity.USERS.value,
            "entity_id": user.id,
        }
    )
    return user


@router.patch(
    "/{user_id}/password",
    response_model=UserResponse,
    dependencies=[Depends(require_permission(PermissionKey.USERS_EDIT.value))],
)
def update_user_password(
    user_id: int,
    data: UserPasswordUpdate,
    background_tasks: BackgroundTasks,
    service: Annotated[UserService, Depends(get_user_service)],
) -> UserResponse:
    user = service.update_password(user_id, data)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    background_tasks.add_task(
        websocket_manager.broadcast,
        {
            "type": RealtimeEvent.USERS_UPDATED.value,
            "entity": RealtimeEntity.USERS.value,
            "entity_id": user.id,
        }
    )
    return user


@router.patch(
    "/{user_id}/status",
    response_model=UserResponse,
    dependencies=[Depends(require_permission(PermissionKey.USERS_DEACTIVATE.value))],
)
def update_user_status(
    user_id: int,
    data: UserStatusUpdate,
    background_tasks: BackgroundTasks,
    service: Annotated[UserService, Depends(get_user_service)],
) -> UserResponse:
    try:
        user = service.update_status(user_id, data)
    except LastActiveAdminError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The last active Admin cannot be deactivated",
        )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    background_tasks.add_task(
        websocket_manager.broadcast,
        {
            "type": RealtimeEvent.USERS_UPDATED.value,
            "entity": RealtimeEntity.USERS.value,
            "entity_id": user.id,
        }
    )
    return user


@router.get(
    "/me/permissions",
    response_model=UserPermissionsResponse,
)
def get_my_permissions(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[UserService, Depends(get_user_service)],
) -> UserPermissionsResponse:
    permissions = service.get_user_permissions(current_user.id)

    if permissions is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    return permissions

@router.get(
    "/{user_id}/permissions",
    response_model=UserPermissionsResponse,
    dependencies=[Depends(require_permission(PermissionKey.PERMISSIONS_MANAGE.value))],
)
def get_user_permissions(
    user_id: int,
    service: Annotated[UserService, Depends(get_user_service)],
) -> UserPermissionsResponse:
    permissions = service.get_user_permissions(user_id)
    if permissions is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    return permissions


@router.put(
    "/{user_id}/permissions",
    response_model=UserPermissionsResponse,
    dependencies=[Depends(require_permission(PermissionKey.PERMISSIONS_MANAGE.value))],
)
def update_user_permissions(
    user_id: int,
    data: UserPermissionsUpdate,
    background_tasks: BackgroundTasks,
    service: Annotated[UserService, Depends(get_user_service)],
) -> UserPermissionsResponse:
    try:
        permissions = service.update_user_permissions(user_id, data)
    except DuplicatePermissionKeysError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Each permission may be specified only once",
        )
    except PermissionNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Permission not found",
        )
    if permissions is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    background_tasks.add_task(
        websocket_manager.broadcast,
        {
            "type": RealtimeEvent.USERS_PERMISSIONS_UPDATED.value,
            "entity": RealtimeEntity.USERS.value,
            "entity_id": permissions.user_id,
        }
    )
    return permissions


@router.delete(
    "/{user_id}/permissions/{permission_key}",
    response_model=UserPermissionsResponse,
    dependencies=[Depends(require_permission(PermissionKey.PERMISSIONS_MANAGE.value))],
)
def delete_user_permission_override(
    user_id: int,
    permission_key: str,
    background_tasks: BackgroundTasks,
    service: Annotated[UserService, Depends(get_user_service)],
) -> UserPermissionsResponse:
    try:
        permissions = service.delete_user_permission_override(
            user_id,
            permission_key,
        )
    except PermissionNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Permission not found",
        )
    if permissions is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    background_tasks.add_task(
        websocket_manager.broadcast,
        {
            "type": RealtimeEvent.USERS_PERMISSIONS_UPDATED.value,
            "entity": RealtimeEntity.USERS.value,
            "entity_id": permissions.user_id,
        }
    )
    return permissions
