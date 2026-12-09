from datetime import datetime
from enum import StrEnum

from sqlalchemy import Enum, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ticketflow.models.base import Base
from ticketflow.models.organization import Organization
from ticketflow.models.user import User


class TicketPriority(StrEnum):
    """Declared from least to most urgent; sorting follows this order."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class TicketStatus(StrEnum):
    """Declared in workflow order; sorting follows this order."""

    OPEN = "open"
    IN_PROGRESS = "in_progress"
    ON_HOLD = "on_hold"
    RESOLVED = "resolved"
    CLOSED = "closed"


def _value_enum(enum: type[StrEnum]) -> Enum:
    return Enum(enum, native_enum=False, values_callable=lambda members: [member.value for member in members])


class Ticket(Base):
    __tablename__ = "tickets"
    # Without it SQLite reuses the id of the last ticket once it is deleted.
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    priority: Mapped[TicketPriority] = mapped_column(_value_enum(TicketPriority))
    status: Mapped[TicketStatus] = mapped_column(_value_enum(TicketStatus))
    category: Mapped[str] = mapped_column(String(60))
    creator_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    assignee_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime]
    updated_at: Mapped[datetime]
    # Set while the ticket is closed.
    closed_at: Mapped[datetime | None]

    organization: Mapped[Organization] = relationship(lazy="joined")
    creator: Mapped[User] = relationship(foreign_keys=[creator_id], lazy="joined")
    assignee: Mapped[User | None] = relationship(foreign_keys=[assignee_id], lazy="joined")
    tag_rows: Mapped[list["TicketTag"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="TicketTag.name"
    )

    @property
    def tags(self) -> list[str]:
        return [row.name for row in self.tag_rows]

    def set_tags(self, names: list[str]) -> None:
        # Rows that stay are reused: deleting and inserting the same key in one flush would clash.
        current = {row.name: row for row in self.tag_rows}
        self.tag_rows = [current.get(name) or TicketTag(name=name) for name in sorted(set(names))]

    @property
    def creator_name(self) -> str:
        return self.creator.full_name

    @property
    def assignee_name(self) -> str | None:
        return self.assignee.full_name if self.assignee else None


class TicketTag(Base):
    __tablename__ = "ticket_tags"

    ticket_id: Mapped[int] = mapped_column(ForeignKey("tickets.id", ondelete="CASCADE"), primary_key=True)
    name: Mapped[str] = mapped_column(String(40), primary_key=True)
