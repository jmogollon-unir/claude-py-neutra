from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ticketflow.models import AuditEntry
from ticketflow.schemas.audit import AuditQuery


class AuditRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, entry: AuditEntry) -> None:
        self._session.add(entry)

    def search(self, query: AuditQuery, organization_id: int | None) -> tuple[list[AuditEntry], int]:
        """Newest first. An organization_id of None does not restrict by organization."""
        conditions = []
        if organization_id is not None:
            conditions.append(AuditEntry.organization_id == organization_id)
        if query.action is not None:
            conditions.append(AuditEntry.action == query.action)
        if query.actor is not None:
            conditions.append(AuditEntry.actor_email == query.actor)
        if query.entity_type is not None:
            conditions.append(AuditEntry.entity_type == query.entity_type)
        if query.entity_id is not None:
            conditions.append(AuditEntry.entity_id == query.entity_id)
        if query.date_from is not None:
            conditions.append(AuditEntry.occurred_at >= _start_of(query.date_from))
        if query.date_to is not None and query.date_to < date.max:
            conditions.append(AuditEntry.occurred_at < _start_of(query.date_to + timedelta(days=1)))
        total = self._session.scalar(select(func.count()).select_from(AuditEntry).where(*conditions)) or 0
        statement = (
            select(AuditEntry)
            .where(*conditions)
            .order_by(AuditEntry.id.desc())
            .offset((query.page - 1) * query.page_size)
            .limit(query.page_size)
        )
        return list(self._session.scalars(statement)), total


def _start_of(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=UTC)
