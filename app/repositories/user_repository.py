from sqlalchemy import select, exists, and_, or_
from sqlalchemy.orm import Session

from app.models.permission import Permission
from app.models.role_permission import role_permissions
from app.models.user_permission_override import UserPermissionOverride
from app.models.user import User


class UserRepository:

    def __init__(self, db: Session):
        self.db = db

    def get_by_username(self, user_name: str) -> User | None:

        statement = select(User).where(
            User.user_name == user_name
        )

        return self.db.scalar(statement)

    def get_by_id(self, user_id: int) -> User | None:

        return self.db.get(User, user_id)

    def has_any_user(self) -> bool:
        statement = select(
            exists().where(User.id.is_not(None))
        )
        return self.db.scalar(statement)


    def create(self, user: User) -> User:
        self.db.add(user)
        self.db.flush()
        return user


    def has_effective_permission(
        self,
        user_id: int,
        role_id: int,
        permission_key: str,
    ) -> bool:

        statement = (
            select(Permission.id)

            .outerjoin(
                role_permissions,
                and_(
                    role_permissions.c.permission_id == Permission.id,
                    role_permissions.c.role_id == role_id,
                )
            )

            .outerjoin(
                UserPermissionOverride,
                and_(
                    UserPermissionOverride.permission_id == Permission.id,
                    UserPermissionOverride.user_id == user_id,
                )
            )

            .where(
                Permission.key == permission_key,
                or_(
                    UserPermissionOverride.is_allowed.is_(True),
                    and_(
                        UserPermissionOverride.permission_id.is_(None),
                        role_permissions.c.permission_id.is_not(None),
                    )
                )
            )
        )


    

        return self.db.scalar(statement) is not None



    def get_effective_permissions(
        self,
        user_id: int,
        role_id: int,
    ) -> list[str]:

        statement = (
            select(Permission.key)

            .outerjoin(
                role_permissions,
                and_(
                    role_permissions.c.permission_id == Permission.id,
                    role_permissions.c.role_id == role_id,
                )
            )

            .outerjoin(
                UserPermissionOverride,
                and_(
                    UserPermissionOverride.permission_id == Permission.id,
                    UserPermissionOverride.user_id == user_id,
                )
            )

            .where(
                or_(
                    UserPermissionOverride.is_allowed.is_(True),

                    and_(
                        UserPermissionOverride.permission_id.is_(None),
                        role_permissions.c.permission_id.is_not(None),
                    )
                )
            )

            .order_by(Permission.key)
        )

        return list(self.db.scalars(statement).all())