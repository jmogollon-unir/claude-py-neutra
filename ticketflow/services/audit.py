"""Recording relevant actions and querying them."""

from typing import Any

from sqlalchemy.orm import Session

from ticketflow.clock import Clock
from ticketflow.errors import Forbidden, OrganizationNotFound
from ticketflow.logs import log_event
from ticketflow.models import AuditAction, AuditEntry, Role, User
from ticketflow.repositories.audit import AuditRepository
from ticketflow.schemas.audit import AuditQuery


class AuditRecorder:
    """Adds entries to the current transaction, so they are saved with the change or not at all.

    The data given to ``record`` must never include passwords, tokens or codes.
    """

    def __init__(self, session: Session, clock: Clock) -> None:
        self._clock = clock
        self._entries = AuditRepository(session)

    def record(
        self,
        action: AuditAction,
        actor: User | None,
        *,
        organization_id: int | None,
        entity_type: str | None = None,
        entity_id: int | None = None,
        data: dict[str, Any] | None = None,
        actor_email: str | None = None,
    ) -> None:
        actor_id = actor.id if actor else None
        self._entries.add(
            AuditEntry(
                occurred_at=self._clock.now(),
                action=action,
                actor_id=actor_id,
                actor_email=actor.email if actor else actor_email,
                organization_id=organization_id,
                entity_type=entity_type,
                entity_id=entity_id,
                data=data or {},
            )
        )
        # The log carries identifiers only; the details stay in the audit trail.
        log_event("audit", action=action, actor_id=actor_id, entity_type=entity_type, entity_id=entity_id)


class AuditService:
    def __init__(self, session: Session) -> None:
        self._entries = AuditRepository(session)

    def search(self, actor: User, query: AuditQuery) -> tuple[list[AuditEntry], int]:
        """Global administrators see everything; organization administrators, their organization."""
        if actor.role == Role.ADMIN:
            return self._entries.search(query, query.organization_id)
        if actor.role != Role.ORG_ADMIN or actor.organization_id is None:
            raise Forbidden
        if query.organization_id not in (None, actor.organization_id):
            raise OrganizationNotFound
        return self._entries.search(query, actor.organization_id)
