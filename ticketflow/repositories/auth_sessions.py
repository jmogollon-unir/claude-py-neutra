from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ticketflow.models import AuthSession, User


class AuthSessionRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, session_id: str) -> AuthSession | None:
        return self._session.get(AuthSession, session_id)

    def add(self, auth_session: AuthSession) -> None:
        self._session.add(auth_session)

    def revoke_all_for_user(self, user_id: int, now: datetime) -> None:
        self._session.execute(
            update(AuthSession)
            .where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
            .values(revoked_at=now)
        )

    def revoke_all_for_organization(self, organization_id: int, now: datetime) -> None:
        members = select(User.id).where(User.organization_id == organization_id)
        self._session.execute(
            update(AuthSession)
            .where(AuthSession.user_id.in_(members), AuthSession.revoked_at.is_(None))
            .values(revoked_at=now)
        )
