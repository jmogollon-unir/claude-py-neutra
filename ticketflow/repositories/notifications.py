from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ticketflow.models import Notification


class NotificationRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, notification: Notification) -> None:
        self._session.add(notification)

    def list_for_user(self, user_id: int, page: int, page_size: int) -> tuple[list[Notification], int]:
        condition = Notification.user_id == user_id
        total = self._session.scalar(select(func.count()).select_from(Notification).where(condition)) or 0
        statement = (
            select(Notification)
            .where(condition)
            .order_by(Notification.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(self._session.scalars(statement)), total

    def claim(self, email: str, user_id: int) -> None:
        """Give an account the notifications sent to its address before it existed."""
        self._session.execute(
            update(Notification)
            .where(Notification.recipient_email == email, Notification.user_id.is_(None))
            .values(user_id=user_id)
        )
