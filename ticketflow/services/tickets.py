"""Ticket management and who may do what with a ticket."""

from sqlalchemy.orm import Session

from ticketflow.clock import Clock
from ticketflow.errors import (
    Forbidden,
    InvalidAssignee,
    NoOrganization,
    OrganizationInactive,
    OrganizationNotFound,
    OrganizationRequired,
    TicketClosed,
    TicketNotFound,
)
from ticketflow.models import Role, Ticket, TicketStatus, User
from ticketflow.repositories.organizations import OrganizationRepository
from ticketflow.repositories.tickets import TicketRepository, TicketScope
from ticketflow.repositories.users import UserRepository
from ticketflow.schemas.ticket import (
    StatusCounts,
    TicketAssignment,
    TicketCreate,
    TicketQuery,
    TicketUpdate,
)

STAFF_ROLES = (Role.ADMIN, Role.ORG_ADMIN, Role.AGENT)
DELETE_ROLES = (Role.ADMIN, Role.ORG_ADMIN)


def is_staff(actor: User) -> bool:
    """Staff may change the status and the assignee of a ticket."""
    return actor.role in STAFF_ROLES


def can_edit(actor: User, ticket: Ticket) -> bool:
    return is_staff(actor) or ticket.status != TicketStatus.CLOSED


def scope_of(actor: User) -> TicketScope:
    if actor.role == Role.ADMIN:
        return TicketScope(organization_id=None, creator_id=None)
    # Checked first: a None organization in the scope would mean "every organization".
    if actor.organization_id is None:
        raise NoOrganization
    creator_id = actor.id if actor.role == Role.CLIENT else None
    return TicketScope(organization_id=actor.organization_id, creator_id=creator_id)


class TicketService:
    def __init__(self, session: Session, clock: Clock) -> None:
        self._session = session
        self._clock = clock
        self._tickets = TicketRepository(session)
        self._users = UserRepository(session)
        self._organizations = OrganizationRepository(session)

    def create(self, actor: User, data: TicketCreate) -> Ticket:
        organization_id = self._organization_for_new_ticket(actor, data.organization_id)
        now = self._clock.now()
        ticket = Ticket(
            organization_id=organization_id,
            title=data.title,
            description=data.description,
            priority=data.priority,
            status=TicketStatus.OPEN,
            category=data.category,
            creator=actor,
            assignee=None,
            created_at=now,
            updated_at=now,
            closed_at=None,
        )
        ticket.set_tags(data.tags)
        self._tickets.add(ticket)
        self._session.commit()
        return ticket

    def get(self, actor: User, ticket_id: int) -> Ticket:
        ticket = self._tickets.get(ticket_id, scope_of(actor))
        if ticket is None:
            raise TicketNotFound
        return ticket

    def search(self, actor: User, query: TicketQuery) -> tuple[list[Ticket], int]:
        return self._tickets.search(scope_of(actor), query)

    def count_by_status(self, actor: User, organization_id: int | None = None) -> StatusCounts:
        scope = scope_of(actor)
        if organization_id is not None:
            if scope.organization_id not in (None, organization_id):
                raise OrganizationNotFound
            scope = TicketScope(organization_id=organization_id, creator_id=scope.creator_id)
        counts = self._tickets.count_by_status(scope)
        return StatusCounts(**counts, total=sum(counts.values()))

    def edit(
        self,
        actor: User,
        ticket_id: int,
        changes: TicketUpdate | None = None,
        status: TicketStatus | None = None,
        assignment: TicketAssignment | None = None,
    ) -> Ticket:
        """Apply any combination of changes in a single transaction."""
        ticket = self.get(actor, ticket_id)
        if (status is not None or assignment is not None) and not is_staff(actor):
            raise Forbidden
        if not can_edit(actor, ticket):
            raise TicketClosed
        # Validated before touching the ticket, so a rejected request changes nothing.
        assignee = None
        if assignment is not None and assignment.assignee_id is not None:
            assignee = self._agent_of(ticket.organization_id, assignment.assignee_id)

        fields = changes.model_dump(exclude_unset=True) if changes else {}
        if not fields and status is None and assignment is None:
            return ticket
        if "tags" in fields:
            ticket.set_tags(fields.pop("tags"))
        for name, value in fields.items():
            setattr(ticket, name, value)
        if status is not None and status != ticket.status:
            ticket.closed_at = self._clock.now() if status == TicketStatus.CLOSED else None
            ticket.status = status
        if assignment is not None:
            ticket.assignee = assignee
        ticket.updated_at = self._clock.now()
        self._session.commit()
        return ticket

    def delete(self, actor: User, ticket_id: int) -> None:
        ticket = self.get(actor, ticket_id)
        if actor.role not in DELETE_ROLES:
            raise Forbidden
        self._tickets.delete(ticket)
        self._session.commit()

    def assignable_agents(self, actor: User, organization_id: int) -> list[User]:
        if not is_staff(actor):
            raise Forbidden
        if actor.role != Role.ADMIN and actor.organization_id != organization_id:
            raise OrganizationNotFound
        members = self._users.list_by_organization(organization_id)
        return [user for user in members if user.role == Role.AGENT and user.is_active]

    def _agent_of(self, organization_id: int, user_id: int) -> User:
        user = self._users.get_in_organization(organization_id, user_id)
        if user is None or user.role != Role.AGENT or not user.is_active:
            raise InvalidAssignee
        return user

    def _organization_for_new_ticket(self, actor: User, requested_id: int | None) -> int:
        if actor.role == Role.ADMIN:
            if requested_id is None:
                raise OrganizationRequired
            organization_id = requested_id
        else:
            organization_id = scope_of(actor).organization_id
            if requested_id not in (None, organization_id):
                raise OrganizationNotFound
        organization = self._organizations.get(organization_id)
        if organization is None:
            raise OrganizationNotFound
        if not organization.is_active:
            raise OrganizationInactive
        return organization_id
