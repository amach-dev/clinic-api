from datetime import datetime

from sqlalchemy import select, update, delete, or_
from sqlalchemy.orm import Session

from app.models.auth_session import AuthSession


class AuthSessionRepository:

    def __init__(self, db: Session):
        self.db = db

    def get_by_token_hash_for_update(
        self,
        token_hash: str,
    ) -> AuthSession | None:

        statement = (
            select(AuthSession)
            .where(AuthSession.token_hash == token_hash)
            .with_for_update()
        )

        return self.db.scalar(statement)

    def create(self, auth_session: AuthSession) -> AuthSession:
        self.db.add(auth_session)
        self.db.flush()
        return auth_session

    def revoke_family(
        self,
        family_id: str,
        revoked_at: datetime,
    ) -> None:

        statement = (
            update(AuthSession)
            .where(
                AuthSession.family_id == family_id,
                AuthSession.revoked_at.is_(None),
            )
            .values(revoked_at=revoked_at)
        )

        self.db.execute(statement)

    def revoke_user_sessions(
        self,
        user_id: int,
        revoked_at: datetime,
    ) -> None:

        statement = (
            update(AuthSession)
            .where(
                AuthSession.user_id == user_id,
                AuthSession.revoked_at.is_(None),
            )
            .values(revoked_at=revoked_at)
        )

        self.db.execute(statement)
        
    def delete_expired(self, now: datetime) -> int:
        statement = delete(AuthSession).where(
            or_(
                AuthSession.expires_at <= now,
                AuthSession.family_expires_at <= now,
            )
        )

        result = self.db.execute(statement)

        return result.rowcount or 0