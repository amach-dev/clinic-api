from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.schemas.auth import LoginRequest, TokenResponse, CurrentUserResponse
from app.services.auth_service import AuthService
from app.dependencies import get_auth_service, get_setup_service, get_current_user, get_user_repository
from app.schemas.auth import SetupRequest, SetupResponse,RefreshRequest
from app.services.refresh_token_service import RefreshTokenService
from app.services.setup_service import (
    SetupService,
    SetupAlreadyCompletedError,
    AdminRoleNotFoundError,
)
from app.services.permission_service import PermissionService
from app.dependencies import get_permission_service,get_refresh_token_service
from app.models.user import User

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


@router.post(
    "/login",
    response_model=TokenResponse
)
def login(
    login_data: LoginRequest,
    service: Annotated[
        AuthService,
        Depends(get_auth_service)
    ]
):

    tokens = service.login(login_data)

    if tokens is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"}
        )

    return TokenResponse(**tokens)


@router.post(
    "/refresh",
    response_model=TokenResponse
)
def refresh(
    data: RefreshRequest,
    service: Annotated[
        RefreshTokenService,
        Depends(get_refresh_token_service)
    ],
):
    tokens = service.refresh_session(data.refresh_token)

    if tokens is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )

    return TokenResponse(**tokens)
@router.get("/setup-status")
def setup_status(
    service: Annotated[AuthService, Depends(get_auth_service)]
):
    return {
        "setup_required": service.is_setup_required()
    }


@router.post(
    "/setup",
    response_model=SetupResponse,
    status_code=status.HTTP_201_CREATED,
)
def setup(
    data: SetupRequest,
    service: Annotated[SetupService, Depends(get_setup_service)],
):
    try:
        service.create_initial_admin(data)

    except SetupAlreadyCompletedError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Initial setup has already been completed",
        )

    except AdminRoleNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Initial setup is not configured correctly",
        )

    return SetupResponse(
        message="Initial admin account created successfully. Please log in."
    )


@router.get("/me", response_model=CurrentUserResponse)
def get_me(
    current_user: Annotated[
        User,
        Depends(get_current_user)
    ],
    permission_service: Annotated[
        PermissionService,
        Depends(get_permission_service)
    ],
):
    return CurrentUserResponse(
        id=current_user.id,
        user_name=current_user.user_name,
        display_name=current_user.display_name,
        phone=current_user.phone,
        role_id=current_user.role_id,
        role_name=current_user.role.name,
        is_active=current_user.is_active,
        created_at=current_user.created_at,
        password_updated_at=current_user.password_updated_at,
        permissions=permission_service.get_effective_permissions(
            user_id=current_user.id,
            role_id=current_user.role_id,
        ),
    )

@router.post("/logout")
def logout(
    data: RefreshRequest,
    service: Annotated[
        RefreshTokenService,
        Depends(get_refresh_token_service)
    ],
):
    service.revoke_session(data.refresh_token)

    return {
        "message": "Logged out successfully"
    }