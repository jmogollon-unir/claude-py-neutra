"""Management of the users of an organization."""

from sqlalchemy.orm import Session

from ticketflow.clock import Clock
from ticketflow.errors import CannotModifySelf, UserNotFound
from ticketflow.models import AuditAction, Organization, Role, User
from ticketflow.repositories.auth_sessions import AuthSessionRepository
from ticketflow.repositories.organizations import OrganizationRepository
from ticketflow.repositories.password_reset_codes import PasswordResetCodeRepository
from ticketflow.repositories.tickets import TicketRepository
from ticketflow.repositories.users import UserRepository
from ticketflow.services.audit import AuditRecorder
from ticketflow.services.permissions import require_user_manager


class UserService:
    def __init__(self, session: Session, clock: Clock) -> None:
        self._session = session
        self._clock = clock
        self._users = UserRepository(session)
        self._organizations = OrganizationRepository(session)
        self._auth_sessions = AuthSessionRepository(session)
        self._reset_codes = PasswordResetCodeRepository(session)
        self._tickets = TicketRepository(session)
        self._audit = AuditRecorder(session, clock)

    def list_members(self, actor: User, organization_id: int) -> tuple[Organization, list[User]]:
        organization = require_user_manager(actor, self._organizations, organization_id)
        return organization, self._users.list_by_organization(organization.id)

    def change_role(self, actor: User, organization_id: int, user_id: int, role: Role) -> User:
        user = self._manageable_member(actor, organization_id, user_id)
        previous = user.role
        if role == previous:
            return user
        if previous == Role.AGENT:
            self._release_tickets(actor, user)
        user.role = role
        self._record(AuditAction.ROLE_CHANGED, actor, user, {"from": previous, "to": role})
        self._session.commit()
        return user

    def deactivate(self, actor: User, organization_id: int, user_id: int) -> User:
        user = self._manageable_member(actor, organization_id, user_id)
        if not user.is_active:
            return user
        now = self._clock.now()
        user.is_active = False
        # So that reactivating the account does not bring old sessions or codes back to life.
        self._auth_sessions.revoke_all_for_user(user.id, now)
        self._reset_codes.invalidate_all_for_user(user.id, now)
        self._release_tickets(actor, user)
        self._record(AuditAction.USER_DEACTIVATED, actor, user)
        self._session.commit()
        return user

    def reactivate(self, actor: User, organization_id: int, user_id: int) -> User:
        user = self._manageable_member(actor, organization_id, user_id)
        if not user.is_active:
            user.is_active = True
            self._record(AuditAction.USER_REACTIVATED, actor, user)
            self._session.commit()
        return user

    def _release_tickets(self, actor: User, agent: User) -> None:
        """Unassign the pending tickets of someone who can no longer work on them."""
        for ticket in self._tickets.find_unfinished(agent.id):
            ticket.assignee = None
            ticket.updated_at = self._clock.now()
            self._audit.record(
                AuditAction.TICKET_UPDATED,
                actor,
                organization_id=ticket.organization_id,
                entity_type="ticket",
                entity_id=ticket.id,
                data={"changes": {"assignee_id": {"from": agent.id, "to": None}}},
            )

    def _record(self, action: AuditAction, actor: User, user: User, data: dict | None = None) -> None:
        self._audit.record(
            action,
            actor,
            organization_id=user.organization_id,
            entity_type="user",
            entity_id=user.id,
            data={"email": user.email, **(data or {})},
        )

    def _manageable_member(self, actor: User, organization_id: int, user_id: int) -> User:
        organization = require_user_manager(actor, self._organizations, organization_id)
        user = self._users.get_in_organization(organization.id, user_id)
        if user is None:
            raise UserNotFound
        if user.id == actor.id:
            raise CannotModifySelf
        return user
