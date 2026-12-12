from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.enums import PERMISSIONS
from app.core.security import hash_password
from app.models.user import User
from app.models.user_permission_override import UserPermissionOverride
from app.repositories.permission_repository import PermissionRepository
from app.repositories.role_repository import RoleRepository
from app.repositories.user_repository import UserRepository
from app.schemas.user import (
    UserCreate,
    UserListResponse,
    UserOptionResponse,
    UserPermissionState,
    UserPermissionsResponse,
    UserPermissionsUpdate,
    UserResponse,
    UserStatusUpdate,
    UserUpdate,
    UserPasswordUpdate,
    UserProfileUpdate,
)
from app.services.management_errors import (
    DuplicatePermissionKeysError,
    DuplicateUsernameError,
    LastActiveAdminError,
    PermissionNotFoundError,
    RoleNotFoundError,
)
from app.services.permission_service import PermissionService
from app.services.refresh_token_service import RefreshTokenService

class UserService:
    def __init__(
        self,
        db: Session,
        user_repository: UserRepository,
        role_repository: RoleRepository,
        permission_repository: PermissionRepository,
        permission_service: PermissionService,
        refresh_token_service: RefreshTokenService,
    ):
        self.db = db
        self.user_repository = user_repository
        self.role_repository = role_repository
        self.permission_repository = permission_repository
        self.permission_service = permission_service
        self.refresh_token_service = refresh_token_service

    def get_users(self, page: int, limit: int) -> UserListResponse:
        users, total_count = self.user_repository.get_all(page, limit)
        return UserListResponse(
            items=[self._to_response(user) for user in users],
            total_count=total_count,
            page=page,
            limit=limit,
        )

    def get_user(self, user_id: int) -> UserResponse | None:
        user = self.user_repository.get_by_id(user_id)
        return self._to_response(user) if user is not None else None

    def get_user_options(
        self,
        search: str | None = None,
        limit: int = 50,
    ) -> list[UserOptionResponse]:
        return [
            UserOptionResponse(**user)
            for user in self.user_repository.get_options(
                search=search,
                limit=limit,
            )
        ]

    def create_user(self, data: UserCreate) -> UserResponse:
        role = self.role_repository.get_fixed_by_id(data.role_id)
        if role is None:
            raise RoleNotFoundError

        if role.name == "Admin" and data.is_active:
            self._lock_admin_role()

        if self.user_repository.username_exists(data.user_name):
            raise DuplicateUsernameError

        user = User(
            user_name=data.user_name,
            display_name=data.display_name,
            phone=data.phone,
            password=hash_password(data.password),
            role_id=role.id,
            role=role,
            is_active=data.is_active,
        )
        try:
            self.user_repository.create(user)
            self.db.commit()
        except IntegrityError as error:
            self.db.rollback()
            if self.user_repository.username_exists(data.user_name):
                raise DuplicateUsernameError from error
            raise
        except Exception:
            self.db.rollback()
            raise

        created_user = self.user_repository.get_by_id(user.id)
        if created_user is None:
            raise RuntimeError("Created user could not be loaded")
        return self._to_response(created_user)

    def update_user(
        self,
        user_id: int,
        data: UserUpdate,
    ) -> UserResponse | None:
        changes = data.model_dump(exclude_unset=True)
        if "role_id" in changes:
            self._lock_admin_role()

        user = self.user_repository.get_by_id_for_update(user_id)
        if user is None:
            return None

        if "user_name" in changes and self.user_repository.username_exists(
            changes["user_name"],
            exclude_user_id=user_id,
        ):
            raise DuplicateUsernameError

        role = None
        if "role_id" in changes:
            role = self.role_repository.get_fixed_by_id(changes["role_id"])
            if role is None:
                raise RoleNotFoundError

            current_role = self.role_repository.get_fixed_by_id(user.role_id)
            if (
                user.is_active
                and current_role is not None
                and current_role.name == "Admin"
                and role.name != "Admin"
                and len(
                    self.user_repository.get_active_admin_ids_for_update()
                ) <= 1
            ):
                raise LastActiveAdminError

        candidate_username = changes.get("user_name", user.user_name)
        try:
            if role is not None:
                user.role = role
                user.role_id = role.id
            for field in ("user_name", "display_name", "phone"):
                if field in changes:
                    setattr(user, field, changes[field])
            self.db.commit()
        except IntegrityError as error:
            self.db.rollback()
            if self.user_repository.username_exists(
                candidate_username,
                exclude_user_id=user_id,
            ):
                raise DuplicateUsernameError from error
            raise
        except Exception:
            self.db.rollback()
            raise

        updated_user = self.user_repository.get_by_id(user_id)
        if updated_user is None:
            raise RuntimeError("Updated user could not be loaded")
        return self._to_response(updated_user)


    def update_password(
        self,
        user_id: int,
        data: UserPasswordUpdate,
    ) -> UserResponse | None:

        user = self.user_repository.get_by_id_for_update(user_id)

        if user is None:
            return None

        try:
            user.password = hash_password(data.new_password)
            user.password_updated_at = func.now()

            # Revoke all sessions in the same transaction.
            self.refresh_token_service.revoke_all_user_sessions(
                user_id,
                commit=False,
            )

            self.db.commit()

        except Exception:
            self.db.rollback()
            raise

        updated_user = self.user_repository.get_by_id(user_id)

        if updated_user is None:
            raise RuntimeError("Updated user could not be loaded")

        return self._to_response(updated_user)
    
    
    def update_status(
        self,
        user_id: int,
        data: UserStatusUpdate,
    ) -> UserResponse | None:
        if not data.is_active:
            self._lock_admin_role()

        user = self.user_repository.get_by_id_for_update(user_id)
        if user is None:
            return None

        if user.is_active and not data.is_active:
            current_role = self.role_repository.get_fixed_by_id(user.role_id)
            if (
                current_role is not None
                and current_role.name == "Admin"
                and len(
                    self.user_repository.get_active_admin_ids_for_update()
                ) <= 1
            ):
                raise LastActiveAdminError

        user.is_active = data.is_active

        try:
            if not data.is_active:
                self.refresh_token_service.revoke_all_user_sessions(
                    user_id,
                    commit=False,
                )

            self.db.commit()

        except Exception:
            self.db.rollback()
            raise

        updated_user = self.user_repository.get_by_id(user_id)
        if updated_user is None:
            raise RuntimeError("Updated user could not be loaded")
        return self._to_response(updated_user)

    def get_user_permissions(
        self,
        user_id: int,
    ) -> UserPermissionsResponse | None:
        user = self.user_repository.get_by_id(user_id)
        if user is None:
            return None

        role_permissions = self.role_repository.get_permission_keys(
            user.role_id
        )
        overrides = self.user_repository.get_overrides(user_id)
        states = [
            UserPermissionState(
                permission_key=key,
                is_allowed=overrides.get(key),
                state=self._override_state(overrides.get(key)),
            )
            for key in PERMISSIONS
        ]
        return UserPermissionsResponse(
            user_id=user_id,
            role_permissions=role_permissions,
            overrides=states,
            effective_permissions=self.permission_service.get_effective_permissions(
                user_id=user_id,
                role_id=user.role_id,
            ),
        )
        
        
    def update_profile(
        self,
        user_id: int,
        data: UserProfileUpdate,
    ) -> UserResponse | None:

        update_data = UserUpdate.model_validate(
            data.model_dump(exclude_unset=True)
        )

        return self.update_user(user_id, update_data)

    def update_user_permissions(
        self,
        user_id: int,
        data: UserPermissionsUpdate,
    ) -> UserPermissionsResponse | None:

        user = self.user_repository.get_by_id_for_update(user_id)

        if user is None:
            return None

        keys = [override.permission_key for override in data.overrides]

        if len(keys) != len(set(keys)):
            raise DuplicatePermissionKeysError

        permissions = self.permission_repository.get_by_keys(keys)

        permissions_by_key = {
            permission.key: permission
            for permission in permissions
        }

        missing_keys = set(keys) - set(permissions_by_key)

        if missing_keys:
            raise PermissionNotFoundError

        existing_overrides = {
            permission_key: override
            for override, permission_key
            in self.user_repository.get_overrides_for_update(user_id)
        }

        requested_keys = set(keys)

        try:
            # Delete overrides that were removed from the new state.
            for permission_key, override in existing_overrides.items():
                if permission_key not in requested_keys:
                    self.user_repository.delete_override(override)

            # Create new overrides or update existing ones.
            for update in data.overrides:
                existing = existing_overrides.get(update.permission_key)

                if existing is None:
                    permission = permissions_by_key[update.permission_key]

                    self.user_repository.add_override(
                        UserPermissionOverride(
                            user_id=user_id,
                            permission_id=permission.id,
                            is_allowed=update.is_allowed,
                        )
                    )
                else:
                    existing.is_allowed = update.is_allowed

            self.db.commit()

        except Exception:
            self.db.rollback()
            raise

        return self.get_user_permissions(user_id)

    def delete_user_permission_override(
        self,
        user_id: int,
        permission_key: str,
    ) -> UserPermissionsResponse | None:
        user = self.user_repository.get_by_id_for_update(user_id)
        if user is None:
            return None

        permission = self.permission_repository.get_by_key(permission_key)
        if permission is None or permission_key not in PERMISSIONS:
            raise PermissionNotFoundError

        try:
            override = self.user_repository.get_override_for_update(
                user_id,
                permission.id,
            )
            if override is not None:
                self.user_repository.delete_override(override)
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

        return self.get_user_permissions(user_id)

    def _lock_admin_role(self) -> None:
        if self.role_repository.get_by_name_for_update("Admin") is None:
            raise RoleNotFoundError

    @staticmethod
    def _override_state(is_allowed: bool | None) -> str:
        if is_allowed is True:
            return "Allow"
        if is_allowed is False:
            return "Deny"
        return "Inherit"

    @staticmethod
    def _to_response(user: User) -> UserResponse:
        return UserResponse(
            id=user.id,
            user_name=user.user_name,
            display_name=user.display_name,
            phone=user.phone,
            role_id=user.role_id,
            role_name=user.role.name,
            is_active=user.is_active,
            password_updated_at=user.password_updated_at,
            created_at=user.created_at,
            updated_at=user.updated_at,
        )
