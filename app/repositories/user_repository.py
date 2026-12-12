from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.role import Role
from app.models.permission import Permission
from app.models.role_permission import role_permissions
from app.models.doctor import Doctor
from app.models.user import User
from app.models.user_permission_override import UserPermissionOverride
from app.enums import PERMISSIONS

class UserRepository:

    def __init__(self, db: Session):
        self.db = db

    def get_by_username(self, user_name: str) -> User | None:

        statement = select(User).where(
            User.user_name == user_name
        )

        return self.db.scalar(statement)

    def get_by_id(self, user_id: int) -> User | None:

        statement = (
            select(User)
            .options(joinedload(User.role))
            .where(User.id == user_id)
        )
        return self.db.scalar(statement)

    def get_by_id_for_update(self, user_id: int) -> User | None:
        statement = (
            select(User)
            .where(User.id == user_id)
            .execution_options(populate_existing=True)
            .with_for_update()
        )
        return self.db.scalar(statement)

    def get_all(
        self,
        page: int,
        limit: int,
    ) -> tuple[list[User], int]:
        total_count = self.db.scalar(select(func.count(User.id))) or 0
        statement = (
            select(User)
            .options(joinedload(User.role))
            .order_by(User.id)
            .offset((page - 1) * limit)
            .limit(limit)
        )
        users = list(self.db.scalars(statement).all())
        return users, total_count

    def get_options(
        self,
        search: str | None = None,
        limit: int = 50,
    ) -> list[dict]:
        linked_doctor = exists().where(
            Doctor.user_id == User.id
        )

        statement = (
            select(
                User.id,
                User.user_name,
                User.display_name,
            )
            .join(User.role)
            .where(
                Role.name == "Doctor",
                User.is_active.is_(True),
                ~linked_doctor,
            )
        )

        if search and search.strip():
            search_term = f"%{search.strip()}%"
            statement = statement.where(
                or_(
                    User.user_name.ilike(search_term),
                    User.display_name.ilike(search_term),
                )
            )

        statement = (
            statement
            .order_by(
                User.display_name.asc(),
                User.user_name.asc(),
                User.id.asc(),
            )
            .limit(limit)
        )

        return [
            dict(row)
            for row in self.db.execute(statement).mappings().all()
        ]

    def username_exists(
        self,
        user_name: str,
        exclude_user_id: int | None = None,
    ) -> bool:
        conditions = [User.user_name == user_name]
        if exclude_user_id is not None:
            conditions.append(User.id != exclude_user_id)
        statement = select(exists().where(*conditions))
        return bool(self.db.scalar(statement))

    def get_active_admin_ids_for_update(self) -> list[int]:
        statement = (
            select(User.id)
            .join(User.role)
            .where(
                User.is_active.is_(True),
                Role.name == "Admin",
            )
            .with_for_update()
        )
        return list(self.db.scalars(statement).all())

    def has_any_user(self) -> bool:
        statement = select(
            exists().where(User.id.is_not(None))
        )
        return self.db.scalar(statement)


    def create(self, user: User) -> User:
        self.db.add(user)
        self.db.flush()
        return user

    def get_override_for_update(
        self,
        user_id: int,
        permission_id: int,
    ) -> UserPermissionOverride | None:
        statement = (
            select(UserPermissionOverride)
            .where(
                UserPermissionOverride.user_id == user_id,
                UserPermissionOverride.permission_id == permission_id,
            )
            .with_for_update()
        )
        return self.db.scalar(statement)

    def get_overrides(self, user_id: int) -> dict[str, bool]:
        statement = (
            select(Permission.key, UserPermissionOverride.is_allowed)
            .join(
                UserPermissionOverride,
                UserPermissionOverride.permission_id == Permission.id,
            )
            .where(UserPermissionOverride.user_id == user_id)
            .order_by(Permission.key)
        )
        return {
            permission_key: is_allowed
            for permission_key, is_allowed in self.db.execute(statement).all()
        }
    
    def get_overrides_for_update(
        self,
        user_id: int,
    ) -> list[tuple[UserPermissionOverride, str]]:

        statement = (
            select(UserPermissionOverride, Permission.key)
            .join(
                Permission,
                UserPermissionOverride.permission_id == Permission.id,
            )
            .where(UserPermissionOverride.user_id == user_id)
            .with_for_update()
        )

        return list(self.db.execute(statement).all())

    def add_override(self, override: UserPermissionOverride) -> None:
        self.db.add(override)

    def delete_override(self, override: UserPermissionOverride) -> None:
        self.db.delete(override)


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
                Permission.key.in_(PERMISSIONS),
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
                Permission.key.in_(PERMISSIONS),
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