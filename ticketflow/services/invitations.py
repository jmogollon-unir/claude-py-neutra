"""Invitations to join an organization through a single-use emailed link."""

from datetime import timedelta
from urllib.parse import urlencode

from sqlalchemy.orm import Session

from ticketflow.clock import Clock
from ticketflow.config import Settings
from ticketflow.errors import EmailNotInvitable, InvalidInvitation, OrganizationInactive
from ticketflow.models import AuditAction, Invitation, Role, User
from ticketflow.repositories.auth_sessions import AuthSessionRepository
from ticketflow.repositories.invitations import InvitationRepository
from ticketflow.repositories.notifications import NotificationRepository
from ticketflow.repositories.organizations import OrganizationRepository
from ticketflow.repositories.users import UserRepository
from ticketflow.labels import ROLE_LABELS
from ticketflow.schemas.invitation import InvitationAccept, InvitationCreate
from ticketflow.security import PasswordHasher, generate_invitation_token, hash_invitation_token
from ticketflow.services.audit import AuditRecorder
from ticketflow.services.email import EmailSender
from ticketflow.services.notifications import Notifier
from ticketflow.services.permissions import require_user_manager

ACCEPT_PATH = "/app/invitations/accept"


class InvitationService:
    def __init__(
        self,
        session: Session,
        settings: Settings,
        clock: Clock,
        hasher: PasswordHasher,
        email_sender: EmailSender,
    ) -> None:
        self._session = session
        self._settings = settings
        self._secret_key = settings.secret_key.get_secret_value()
        self._clock = clock
        self._hasher = hasher
        self._notifier = Notifier(session, clock, email_sender)
        self._notifications = NotificationRepository(session)
        self._audit = AuditRecorder(session, clock)
        self._users = UserRepository(session)
        self._organizations = OrganizationRepository(session)
        self._invitations = InvitationRepository(session)
        self._auth_sessions = AuthSessionRepository(session)

    def invite(self, actor: User, organization_id: int, data: InvitationCreate) -> Invitation:
        organization = require_user_manager(actor, self._organizations, organization_id)
        if not organization.is_active:
            raise OrganizationInactive
        existing = self._users.get_by_email(data.email)
        if not _can_join(existing):
            raise EmailNotInvitable

        now = self._clock.now()
        token = generate_invitation_token()
        self._invitations.close_pending(organization.id, data.email, now)
        invitation = Invitation(
            organization=organization,
            email=data.email,
            role=data.role,
            token_hash=hash_invitation_token(self._secret_key, token),
            invited_by_id=actor.id,
            created_at=now,
            expires_at=now + timedelta(hours=self._settings.invitation_ttl_hours),
        )
        self._invitations.add(invitation)

        link = f"{self._settings.public_base_url.rstrip('/')}{ACCEPT_PATH}?{urlencode({'token': token})}"
        role = ROLE_LABELS[invitation.role]
        self._notifier.invitation(
            invitation.email,
            existing,
            subject=f"TicketFlow: invitación a {organization.name}",
            summary=f"Te han invitado a {organization.name} como {role}. El enlace se envió a tu correo.",
            body=(
                f"Te han invitado a {organization.name} como {role}.\n"
                f"Acepta la invitación en este enlace: {link}\n"
                f"Caduca en {self._settings.invitation_ttl_hours} horas y solo puede usarse una vez."
            ),
        )
        self._audit.record(
            AuditAction.USER_INVITED,
            actor,
            organization_id=organization.id,
            entity_type="user",
            entity_id=existing.id if existing else None,
            data={"email": invitation.email, "role": invitation.role},
        )
        self._session.commit()
        self._notifier.deliver()
        return invitation

    def find_pending(self, token: str) -> Invitation:
        invitation = self._invitations.get_by_token_hash(hash_invitation_token(self._secret_key, token))
        if (
            invitation is None
            or invitation.closed_at is not None
            or invitation.expires_at <= self._clock.now()
            or not invitation.organization.is_active
        ):
            raise InvalidInvitation
        return invitation

    def accept(self, data: InvitationAccept) -> User:
        invitation = self.find_pending(data.token)
        user = self._users.get_by_email(invitation.email)
        # The account may have joined an organization or been disabled since the invitation was sent.
        if not _can_join(user):
            raise InvalidInvitation
        now = self._clock.now()
        if not self._invitations.consume(invitation.id, now):
            raise InvalidInvitation

        previous_role = user.role if user else None
        if user is None:
            user = User(email=invitation.email, created_at=now)
            self._users.add(user)
        else:
            # The link proves ownership of the address. Whoever registered the account before
            # may not be its owner, so the password is replaced and open sessions are closed.
            self._auth_sessions.revoke_all_for_user(user.id, now)
        user.full_name = data.full_name
        user.password_hash = self._hasher.hash(data.password)
        user.role = invitation.role
        user.organization = invitation.organization
        self._session.flush()
        self._notifications.claim(user.email, user.id)
        self._audit.record(
            AuditAction.INVITATION_ACCEPTED,
            user,
            organization_id=invitation.organization_id,
            entity_type="user",
            entity_id=user.id,
            data={"role": invitation.role, "previous_role": previous_role},
        )
        self._session.commit()
        return user


def _can_join(user: User | None) -> bool:
    """New addresses, and active accounts that signed up on their own, can join an organization."""
    return user is None or (user.is_active and user.organization_id is None and user.role != Role.ADMIN)
