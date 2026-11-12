from sqlalchemy.orm import Session

from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.repositories.role_repository import RoleRepository
from app.schemas.auth import SetupRequest
from app.core.security import hash_password


class SetupAlreadyCompletedError(Exception):
    pass


class AdminRoleNotFoundError(Exception):
    pass


class SetupService:
    def __init__(
        self,
        db: Session,
        user_repository: UserRepository,
        role_repository: RoleRepository,
    ):
        self.db = db
        self.user_repository = user_repository
        self.role_repository = role_repository

    def create_initial_admin(self, data: SetupRequest) -> User:

        with self.db.begin():

            # Lock the Admin role to prevent concurrent setup requests
            admin_role = self.role_repository.get_by_name_for_update("Admin")

            if admin_role is None:
                raise AdminRoleNotFoundError(
                    "Admin role is not configured"
                )

            # Check whether setup has already been completed
            if self.user_repository.has_any_user():
                raise SetupAlreadyCompletedError(
                    "Initial setup has already been completed"
                )

            # Create the initial Admin user
            user = User(
                user_name=data.user_name,
                display_name=data.display_name,
                password=hash_password(data.password),
                is_active=True,
                role_id=admin_role.id,
            )

            self.user_repository.create(user)

        return user