from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.initial_data import PERMISSIONS
from app.models.permission import Permission


class PermissionRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_fixed_permissions(self) -> list[Permission]:
        rows = self.db.scalars(
            select(Permission).where(Permission.key.in_(PERMISSIONS))
        ).all()
        permissions_by_key = {
            permission.key: permission for permission in rows
        }
        return [
            permissions_by_key[key]
            for key in PERMISSIONS
            if key in permissions_by_key
        ]

    def get_by_keys(self, keys: list[str]) -> list[Permission]:
        if not keys:
            return []
        statement = select(Permission).where(
            Permission.key.in_(keys),
            Permission.key.in_(PERMISSIONS),
        )
        return list(self.db.scalars(statement).all())

    def get_by_key(self, key: str) -> Permission | None:
        if key not in PERMISSIONS:
            return None
        statement = select(Permission).where(Permission.key == key)
        return self.db.scalar(statement)
