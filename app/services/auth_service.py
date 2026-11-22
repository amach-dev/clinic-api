from app.repositories.user_repository import UserRepository
from app.schemas.auth import LoginRequest
from app.core.security import verify_password
from app.services.refresh_token_service import RefreshTokenService


class AuthService:

    def __init__(
        self,
        repository: UserRepository,
        refresh_token_service: RefreshTokenService,
    ):
        self.repository = repository
        self.refresh_token_service = refresh_token_service

    def login(self, login_data: LoginRequest) -> dict | None:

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

        return self.refresh_token_service.create_session(
            user.id
        )

    def is_setup_required(self) -> bool:
        return not self.repository.has_any_user()