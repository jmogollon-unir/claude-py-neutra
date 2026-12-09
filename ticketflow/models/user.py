from datetime import datetime
from enum import StrEnum

from sqlalchemy import Enum, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ticketflow.models.base import Base
from ticketflow.models.organization import Organization


class Role(StrEnum):
    ADMIN = "admin"
    ORG_ADMIN = "org_admin"
    AGENT = "agent"
    CLIENT = "client"


def role_column() -> Enum:
    return Enum(Role, native_enum=False, values_callable=lambda roles: [role.value for role in roles])


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    full_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[Role] = mapped_column(role_column())
    # None for global administrators and for clients who signed up on their own.
    organization_id: Mapped[int | None] = mapped_column(ForeignKey("organizations.id"), index=True)
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime]

    organization: Mapped[Organization | None] = relationship(lazy="joined")

    @property
    def can_sign_in(self) -> bool:
        return self.is_active and (self.organization is None or self.organization.is_active)
