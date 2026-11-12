from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.role import Role


class RoleRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_name_for_update(self, name: str) -> Role | None:
        statement = (
            select(Role)
            .where(Role.name == name)
            .with_for_update()
        )
        return self.db.scalar(statement)