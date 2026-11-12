from app.repositories.user_repository import UserRepository
from app.schemas.auth import LoginRequest

from app.core.security import (
    verify_password,
    create_access_token
)


class AuthService:

    def __init__(self, repository: UserRepository):
        self.repository = repository

    def login(self, login_data: LoginRequest) -> str | None:

        user = self.repository.get_by_username(
            login_data.user_name
        )

        if user is None:
            return None

        if not user.is_active:
            return None

        if not verify_password(
            login_data.password,
            user.password
        ):
            return None

        return create_access_token(user.id)


    def is_setup_required(self) -> bool:
        return not self.repository.has_any_user()