from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_refresh_token,
    ACCESS_TOKEN_EXPIRE_SECONDS,
    REFRESH_TOKEN_EXPIRE_DAYS,
    SESSION_MAX_AGE_DAYS,
)
from app.models.auth_session import AuthSession
from app.repositories.auth_session_repository import AuthSessionRepository
from app.repositories.user_repository import UserRepository


class RefreshTokenService:

    def __init__(
        self,
        db: Session,
        session_repository: AuthSessionRepository,
        user_repository: UserRepository,
    ):
        self.db = db
        self.session_repository = session_repository
        self.user_repository = user_repository

    @staticmethod
    def _utcnow() -> datetime:
        # Database columns use timezone-naive UTC datetimes.
        return datetime.now(timezone.utc).replace(tzinfo=None)

    @staticmethod
    def _get_refresh_expiration(
        now: datetime,
        family_expires_at: datetime,
    ) -> datetime:

        token_expires_at = now + timedelta(
            days=REFRESH_TOKEN_EXPIRE_DAYS
        )

        return min(token_expires_at, family_expires_at)

    @staticmethod
    def _build_token_response(
        user_id: int,
        refresh_token: str,
    ) -> dict:

        return {
            "access_token": create_access_token(user_id),
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "expires_in": ACCESS_TOKEN_EXPIRE_SECONDS,
        }

    def create_session(self, user_id: int) -> dict:
        """
        Create a new login session and issue both tokens.
        """

        now = self._utcnow()
        refresh_token = create_refresh_token()
        family_id = str(uuid4())

        family_expires_at = now + timedelta(
            days=SESSION_MAX_AGE_DAYS
        )

        refresh_expires_at = self._get_refresh_expiration(
            now,
            family_expires_at,
        )

        auth_session = AuthSession(
            user_id=user_id,
            family_id=family_id,
            token_hash=hash_refresh_token(refresh_token),
            expires_at=refresh_expires_at,
            family_expires_at=family_expires_at,
        )

        try:
            self.session_repository.delete_expired(now)
            self.session_repository.create(auth_session)
            self.db.commit()

        except Exception:
            self.db.rollback()
            raise

        return self._build_token_response(
            user_id,
            refresh_token,
        )

    def refresh_session(
        self,
        refresh_token: str,
    ) -> dict | None:
        """
        Validate and rotate a Refresh Token.

        Returns new tokens when valid, otherwise None.
        """

        if not refresh_token:
            return None

        token_hash = hash_refresh_token(refresh_token)

        try:
            current_session = (
                self.session_repository
                .get_by_token_hash_for_update(token_hash)
            )

            if current_session is None:
                return None

            now = self._utcnow()

            # Expiration must be checked before token reuse.
            if (
                current_session.expires_at <= now
                or current_session.family_expires_at <= now
            ):
                self.session_repository.delete_expired(now)

                self.db.commit()
                return None


            # A revoked but still valid token being reused
            # indicates possible token theft.
            if current_session.revoked_at is not None:
                self.session_repository.revoke_family(
                    current_session.family_id,
                    now,
                )

                self.db.commit()
                return None

            # Lock and retrieve the user before issuing new tokens.
            user = self.user_repository.get_by_id_for_update(
                current_session.user_id
            )

            if user is None or not user.is_active:
                self.session_repository.revoke_family(
                    current_session.family_id,
                    now,
                )

                self.db.commit()
                return None

            # Revoke the old token.
            current_session.revoked_at = now
            current_session.last_used_at = now

            # Generate a new Refresh Token in the same session family.
            new_refresh_token = create_refresh_token()

            new_session = AuthSession(
                user_id=current_session.user_id,
                family_id=current_session.family_id,
                token_hash=hash_refresh_token(new_refresh_token),
                expires_at=self._get_refresh_expiration(
                    now,
                    current_session.family_expires_at,
                ),
                family_expires_at=current_session.family_expires_at,
            )

            self.session_repository.delete_expired(now)

            self.session_repository.create(new_session)

            self.db.commit()

            return self._build_token_response(
                user.id,
                new_refresh_token,
            )

        except Exception:
            self.db.rollback()
            raise

    def revoke_session(
        self,
        refresh_token: str,
    ) -> bool:
        """
        Revoke the complete login session associated with a token.
        """

        if not refresh_token:
            return False

        token_hash = hash_refresh_token(refresh_token)

        try:
            current_session = (
                self.session_repository
                .get_by_token_hash_for_update(token_hash)
            )

            if current_session is None:
                return False

            self.session_repository.revoke_family(
                current_session.family_id,
                self._utcnow(),
            )

            self.db.commit()
            return True

        except Exception:
            self.db.rollback()
            raise

    def revoke_all_user_sessions(
        self,
        user_id: int,
        *,
        commit: bool = True,
    ) -> None:
        """
        Revoke all sessions belonging to a user.

        When commit=False, the caller controls the transaction.
        """

        try:
            self.session_repository.revoke_user_sessions(
                user_id,
                self._utcnow(),
            )

            if commit:
                self.db.commit()

        except Exception:
            if commit:
                self.db.rollback()
            raise