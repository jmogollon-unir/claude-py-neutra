from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ticketflow.models import Invitation


class InvitationRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, invitation: Invitation) -> None:
        self._session.add(invitation)

    def get_by_token_hash(self, token_hash: str) -> Invitation | None:
        return self._session.scalar(select(Invitation).where(Invitation.token_hash == token_hash))

    def close_pending(self, organization_id: int, email: str, now: datetime) -> None:
        self._session.execute(
            update(Invitation)
            .where(
                Invitation.organization_id == organization_id,
                Invitation.email == email,
                Invitation.closed_at.is_(None),
            )
            .values(closed_at=now)
        )

    def consume(self, invitation_id: int, now: datetime) -> bool:
        """Close the invitation; False if it was already closed."""
        result = self._session.execute(
            update(Invitation)
            .where(Invitation.id == invitation_id, Invitation.closed_at.is_(None))
            .values(closed_at=now)
        )
        return result.rowcount == 1
