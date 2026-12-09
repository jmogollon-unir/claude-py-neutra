"""Organization management, reserved to the global administrator."""

from sqlalchemy.orm import Session

from ticketflow.clock import Clock
from ticketflow.errors import OrganizationNameTaken, OrganizationNotFound
from ticketflow.models import Organization, User
from ticketflow.repositories.auth_sessions import AuthSessionRepository
from ticketflow.repositories.organizations import OrganizationRepository
from ticketflow.schemas.organization import OrganizationCreate
from ticketflow.services.permissions import require_global_admin


class OrganizationService:
    def __init__(self, session: Session, clock: Clock) -> None:
        self._session = session
        self._clock = clock
        self._organizations = OrganizationRepository(session)
        self._auth_sessions = AuthSessionRepository(session)

    def create(self, actor: User, data: OrganizationCreate) -> Organization:
        require_global_admin(actor)
        if self._organizations.get_by_name(data.name) is not None:
            raise OrganizationNameTaken
        organization = Organization(
            name=data.name, name_key=data.name.casefold(), created_at=self._clock.now()
        )
        self._organizations.add(organization)
        self._session.commit()
        return organization

    def list_all(self, actor: User) -> list[Organization]:
        require_global_admin(actor)
        return self._organizations.list_all()

    def get(self, actor: User, organization_id: int) -> Organization:
        require_global_admin(actor)
        organization = self._organizations.get(organization_id)
        if organization is None:
            raise OrganizationNotFound
        return organization

    def deactivate(self, actor: User, organization_id: int) -> Organization:
        organization = self.get(actor, organization_id)
        organization.is_active = False
        self._auth_sessions.revoke_all_for_organization(organization.id, self._clock.now())
        self._session.commit()
        return organization
