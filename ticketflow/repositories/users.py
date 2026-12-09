from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ticketflow.models import User


class UserRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, user_id: int) -> User | None:
        return self._session.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        return self._session.scalar(select(User).where(User.email == email))

    def get_in_organization(self, organization_id: int, user_id: int) -> User | None:
        return self._session.scalar(
            select(User).where(User.id == user_id, User.organization_id == organization_id)
        )

    def list_by_organization(self, organization_id: int) -> list[User]:
        query = select(User).where(User.organization_id == organization_id).order_by(User.full_name, User.id)
        return list(self._session.scalars(query))

    def count(self) -> int:
        return self._session.scalar(select(func.count()).select_from(User)) or 0

    def add(self, user: User) -> None:
        self._session.add(user)
