from fastapi import APIRouter, status

from ticketflow.models import Organization
from ticketflow.routers.api.dependencies import CurrentUser
from ticketflow.routers.dependencies import DbId, OrganizationServiceDep
from ticketflow.schemas.organization import OrganizationCreate, OrganizationRead

router = APIRouter(prefix="/api/v1/organizations", tags=["organizations"])


@router.post("", response_model=OrganizationRead, status_code=status.HTTP_201_CREATED)
def create_organization(
    data: OrganizationCreate, actor: CurrentUser, service: OrganizationServiceDep
) -> Organization:
    return service.create(actor, data)


@router.get("", response_model=list[OrganizationRead])
def list_organizations(actor: CurrentUser, service: OrganizationServiceDep) -> list[Organization]:
    return service.list_all(actor)


@router.get("/{organization_id}", response_model=OrganizationRead)
def get_organization(
    organization_id: DbId, actor: CurrentUser, service: OrganizationServiceDep
) -> Organization:
    return service.get(actor, organization_id)


@router.post("/{organization_id}/deactivate", response_model=OrganizationRead)
def deactivate_organization(
    organization_id: DbId, actor: CurrentUser, service: OrganizationServiceDep
) -> Organization:
    return service.deactivate(actor, organization_id)
