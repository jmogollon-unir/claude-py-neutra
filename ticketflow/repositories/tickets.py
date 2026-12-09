from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import ColumnElement, Select, case, func, or_, select, update
from sqlalchemy.orm import Session

from ticketflow.models import Ticket, TicketPriority, TicketStatus, TicketTag, User
from ticketflow.schemas.ticket import SortDirection, TicketFilters, TicketQuery, TicketSort
from ticketflow.text import fold

FINISHED_STATUSES = (TicketStatus.RESOLVED, TicketStatus.CLOSED)


@dataclass(frozen=True)
class TicketScope:
    """The tickets someone is allowed to see. None means no restriction on that column."""

    organization_id: int | None
    creator_id: int | None

    def conditions(self) -> list[ColumnElement[bool]]:
        conditions = []
        if self.organization_id is not None:
            conditions.append(Ticket.organization_id == self.organization_id)
        if self.creator_id is not None:
            conditions.append(Ticket.creator_id == self.creator_id)
        return conditions


def _rank(column, enum) -> ColumnElement[int]:
    return case({member.value: position for position, member in enumerate(enum)}, value=column)


def _user_name(user_id) -> ColumnElement[str]:
    return select(func.fold(User.full_name)).where(User.id == user_id).scalar_subquery()


# The only expressions a client can sort by: its input never becomes part of the SQL.
SORT_EXPRESSIONS: dict[TicketSort, ColumnElement] = {
    TicketSort.ID: Ticket.id,
    TicketSort.ORGANIZATION_ID: Ticket.organization_id,
    TicketSort.TITLE: func.fold(Ticket.title),
    TicketSort.DESCRIPTION: func.fold(Ticket.description),
    TicketSort.PRIORITY: _rank(Ticket.priority, TicketPriority),
    TicketSort.STATUS: _rank(Ticket.status, TicketStatus),
    TicketSort.CATEGORY: func.fold(Ticket.category),
    # By the first tag in alphabetical order.
    TicketSort.TAGS: select(func.min(func.fold(TicketTag.name)))
    .where(TicketTag.ticket_id == Ticket.id)
    .scalar_subquery(),
    TicketSort.CREATOR_ID: Ticket.creator_id,
    TicketSort.CREATOR_NAME: _user_name(Ticket.creator_id),
    TicketSort.ASSIGNEE_ID: Ticket.assignee_id,
    TicketSort.ASSIGNEE_NAME: _user_name(Ticket.assignee_id),
    TicketSort.CREATED_AT: Ticket.created_at,
    TicketSort.UPDATED_AT: Ticket.updated_at,
    TicketSort.CLOSED_AT: Ticket.closed_at,
}


class TicketRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, ticket: Ticket) -> None:
        self._session.add(ticket)

    def delete(self, ticket: Ticket) -> None:
        self._session.delete(ticket)

    def get(self, ticket_id: int, scope: TicketScope) -> Ticket | None:
        return self._session.scalar(select(Ticket).where(Ticket.id == ticket_id, *scope.conditions()))

    def search(self, scope: TicketScope, query: TicketQuery) -> tuple[list[Ticket], int]:
        conditions = scope.conditions() + _filters(query)
        total = self._session.scalar(select(func.count()).select_from(Ticket).where(*conditions)) or 0
        statement = _ordered(scope, query).offset((query.page - 1) * query.page_size).limit(query.page_size)
        return list(self._session.scalars(statement)), total

    def find_all(self, scope: TicketScope, filters: TicketFilters, limit: int) -> list[Ticket]:
        return list(self._session.scalars(_ordered(scope, filters).limit(limit)))

    def count_opened_by_assignee(
        self, organization_id: int, start: datetime, end: datetime
    ) -> dict[int | None, int]:
        """Tickets created in the period, by who has them now. The None key is the unassigned ones."""
        return self._count_by_assignee(organization_id, Ticket.created_at, start, end)

    def count_closed_by_assignee(
        self, organization_id: int, start: datetime, end: datetime
    ) -> dict[int | None, int]:
        # Only closed tickets have a closing date.
        return self._count_by_assignee(organization_id, Ticket.closed_at, start, end)

    def _count_by_assignee(
        self, organization_id: int, moment, start: datetime, end: datetime
    ) -> dict[int | None, int]:
        statement = (
            select(Ticket.assignee_id, func.count())
            .where(Ticket.organization_id == organization_id, moment >= start, moment < end)
            .group_by(Ticket.assignee_id)
        )
        return dict(self._session.execute(statement).all())

    def count_by_status(self, scope: TicketScope) -> dict[TicketStatus, int]:
        statement = select(Ticket.status, func.count()).where(*scope.conditions()).group_by(Ticket.status)
        return dict(self._session.execute(statement).all())

    def release_unfinished(self, assignee_id: int, now: datetime) -> None:
        """Unassign the pending tickets of someone who can no longer work on them."""
        self._session.execute(
            update(Ticket)
            .where(Ticket.assignee_id == assignee_id, Ticket.status.not_in(FINISHED_STATUSES))
            .values(assignee_id=None, updated_at=now)
        )


def _ordered(scope: TicketScope, filters: TicketFilters) -> Select[tuple[Ticket]]:
    expression = SORT_EXPRESSIONS[filters.sort]
    ascending = filters.dir == SortDirection.ASC
    order = (expression.asc() if ascending else expression.desc()).nulls_last()
    # The id breaks ties, so pages never overlap.
    return (
        select(Ticket)
        .where(*scope.conditions(), *_filters(filters))
        .order_by(order, Ticket.id.asc() if ascending else Ticket.id.desc())
    )


def _start_of(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=UTC)


def _filters(query: TicketFilters) -> list[ColumnElement[bool]]:
    conditions = []
    if query.q:
        term = fold(query.q)
        conditions.append(
            or_(
                func.fold(Ticket.title).contains(term, autoescape=True),
                func.fold(Ticket.description).contains(term, autoescape=True),
            )
        )
    if query.status is not None:
        conditions.append(Ticket.status == query.status)
    if query.priority is not None:
        conditions.append(Ticket.priority == query.priority)
    if query.category is not None:
        conditions.append(Ticket.category == query.category)
    if query.tag is not None:
        conditions.append(Ticket.tag_rows.any(TicketTag.name == query.tag))
    if query.assignee_id is not None:
        conditions.append(Ticket.assignee_id == query.assignee_id)
    if query.organization_id is not None:
        conditions.append(Ticket.organization_id == query.organization_id)
    if query.created_from is not None:
        conditions.append(Ticket.created_at >= _start_of(query.created_from))
    if query.created_to is not None and query.created_to < date.max:
        conditions.append(Ticket.created_at < _start_of(query.created_to + timedelta(days=1)))
    return conditions
