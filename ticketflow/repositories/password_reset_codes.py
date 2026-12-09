from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ticketflow.models import PasswordResetCode


class PasswordResetCodeRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, code: PasswordResetCode) -> None:
        self._session.add(code)

    def get_unused_for_user(self, user_id: int) -> PasswordResetCode | None:
        return self._session.scalar(
            select(PasswordResetCode)
            .where(PasswordResetCode.user_id == user_id, PasswordResetCode.used_at.is_(None))
            .order_by(PasswordResetCode.id.desc())
            .limit(1)
        )

    def invalidate_all_for_user(self, user_id: int, now: datetime) -> None:
        self._session.execute(
            update(PasswordResetCode)
            .where(PasswordResetCode.user_id == user_id, PasswordResetCode.used_at.is_(None))
            .values(used_at=now)
        )

    def consume(self, code_id: int, now: datetime) -> bool:
        """Mark the code as used; False if it had already been consumed."""
        result = self._session.execute(
            update(PasswordResetCode)
            .where(PasswordResetCode.id == code_id, PasswordResetCode.used_at.is_(None))
            .values(used_at=now)
        )
        return result.rowcount == 1
