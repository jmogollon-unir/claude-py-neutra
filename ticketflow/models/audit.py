from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from ticketflow.models.base import Base


class AuditAction(StrEnum):
    REGISTERED = "auth.registered"
    LOGIN = "auth.login"
    LOGIN_FAILED = "auth.login_failed"
    LOGOUT = "auth.logout"
    PASSWORD_RESET_REQUESTED = "auth.password_reset_requested"
    PASSWORD_RESET = "auth.password_reset"
    ORGANIZATION_CREATED = "organization.created"
    ORGANIZATION_DEACTIVATED = "organization.deactivated"
    USER_INVITED = "user.invited"
    INVITATION_ACCEPTED = "user.invitation_accepted"
    ROLE_CHANGED = "user.role_changed"
    USER_DEACTIVATED = "user.deactivated"
    USER_REACTIVATED = "user.reactivated"
    TICKET_CREATED = "ticket.created"
    TICKET_UPDATED = "ticket.updated"
    TICKET_DELETED = "ticket.deleted"
    TICKETS_EXPORTED = "export.tickets"
    REPORT_EXPORTED = "export.monthly_report"


class AuditEntry(Base):
    """One recorded action. Entries are only ever added."""

    __tablename__ = "audit_entries"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(primary_key=True)
    occurred_at: Mapped[datetime] = mapped_column(index=True)
    action: Mapped[str] = mapped_column(String(50), index=True)
    # No foreign keys: an entry must survive whatever it describes. The email is a copy of the
    # one used at the time; for a failed login it is the one that was tried.
    actor_id: Mapped[int | None]
    actor_email: Mapped[str | None] = mapped_column(String(254), index=True)
    organization_id: Mapped[int | None] = mapped_column(index=True)
    entity_type: Mapped[str | None] = mapped_column(String(30))
    entity_id: Mapped[int | None]
    data: Mapped[dict[str, Any]] = mapped_column(JSON)
