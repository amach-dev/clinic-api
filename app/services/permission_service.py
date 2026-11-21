from app.repositories.permission_repository import PermissionRepository
from app.repositories.user_repository import UserRepository
from app.schemas.permission import (
    PermissionCatalogResponse,
    PermissionCategory,
)


class PermissionService:

    def __init__(
        self,
        repository: UserRepository,
        permission_repository: PermissionRepository,
    ):
        self.repository = repository
        self.permission_repository = permission_repository

    def get_catalog(self) -> PermissionCatalogResponse:
        categories: dict[str, list[str]] = {}
        for permission in self.permission_repository.get_fixed_permissions():
            module = permission.key.partition(".")[0]
            categories.setdefault(module, []).append(permission.key)
        return PermissionCatalogResponse(
            categories=[
                PermissionCategory(module=module, permissions=permissions)
                for module, permissions in categories.items()
            ]
        )

    def has_permission(
        self,
        user_id: int,
        role_id: int,
        permission_key: str,
    ) -> bool:

        return self.repository.has_effective_permission(
            user_id=user_id,
            role_id=role_id,
            permission_key=permission_key,
        )


    def get_effective_permissions(
        self,
        user_id: int,
        role_id: int,
    ) -> list[str]:

        return self.repository.get_effective_permissions(
            user_id=user_id,
            role_id=role_id,
        )