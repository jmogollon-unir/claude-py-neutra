"""Who may manage what. Every management operation goes through these checks."""

from ticketflow.errors import Forbidden, OrganizationNotFound
from ticketflow.models import Organization, Role, User
from ticketflow.repositories.organizations import OrganizationRepository


def require_global_admin(actor: User) -> None:
    if actor.role != Role.ADMIN:
        raise Forbidden


def require_user_manager(
    actor: User, organizations: OrganizationRepository, organization_id: int
) -> Organization:
    """Return the organization if the actor may manage its users."""
    if actor.role not in (Role.ADMIN, Role.ORG_ADMIN):
        raise Forbidden
    # Another organization looks the same as a missing one, so its existence is not revealed.
    if actor.role == Role.ORG_ADMIN and actor.organization_id != organization_id:
        raise OrganizationNotFound
    organization = organizations.get(organization_id)
    if organization is None:
        raise OrganizationNotFound
    return organization
