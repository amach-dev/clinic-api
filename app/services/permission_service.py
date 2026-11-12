from app.repositories.user_repository import UserRepository


class PermissionService:

    def __init__(self, repository: UserRepository):
        self.repository = repository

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