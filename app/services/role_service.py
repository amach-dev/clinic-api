from app.repositories.role_repository import RoleRepository
from app.schemas.role import RoleResponse


class RoleService:

    def __init__(
        self,
        role_repository: RoleRepository,
    ):
        self.role_repository = role_repository

    def get_roles(self) -> list[RoleResponse]:
        roles = self.role_repository.get_fixed_roles()

        return [
            self._to_response(role.id, role.name)
            for role in roles
        ]

    def get_role(self, role_id: int) -> RoleResponse | None:
        role = self.role_repository.get_fixed_by_id(role_id)

        if role is None:
            return None

        return self._to_response(role.id, role.name)

    def _to_response(self, role_id: int, name: str) -> RoleResponse:
        return RoleResponse(
            id=role_id,
            name=name,
            permissions=self.role_repository.get_permission_keys(role_id),
        )