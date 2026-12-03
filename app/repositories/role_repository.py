from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.initial_data import ROLES
from app.enums import PERMISSIONS
from app.models.permission import Permission
from app.models.role import Role
from app.models.role_permission import role_permissions

class RoleRepository:

    def __init__(self, db: Session):
        self.db = db

    def get_fixed_roles(self) -> list[Role]:
        statement = (
            select(Role)
            .where(Role.name.in_(ROLES))
            .order_by(Role.name)
        )
        return list(self.db.scalars(statement).all())

    def get_fixed_by_id(self, role_id: int) -> Role | None:
        statement = select(Role).where(
            Role.id == role_id,
            Role.name.in_(ROLES),
        )
        return self.db.scalar(statement)

    def get_by_name_for_update(self, name: str) -> Role | None:
        statement = (
            select(Role)
            .where(Role.name == name)
            .with_for_update()
        )
        return self.db.scalar(statement)

    def get_permission_keys(self, role_id: int) -> list[str]:
        statement = (
            select(Permission.key)
            .join(
                role_permissions,
                role_permissions.c.permission_id == Permission.id,
            )
            .where(
                role_permissions.c.role_id == role_id,
                Permission.key.in_(PERMISSIONS),
            )
            .order_by(Permission.key)
        )
        return list(self.db.scalars(statement).all())