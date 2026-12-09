from fastapi import APIRouter, status

from ticketflow.models import Invitation, User
from ticketflow.routers.api.dependencies import CurrentUser
from ticketflow.routers.dependencies import DbId, InvitationServiceDep, UserServiceDep
from ticketflow.schemas.invitation import InvitationAccept, InvitationCreate, InvitationRead
from ticketflow.schemas.user import RoleChangeRequest, UserRead

router = APIRouter(prefix="/api/v1", tags=["users"])
MEMBER = "/organizations/{organization_id}/users/{user_id}"


@router.get("/organizations/{organization_id}/users", response_model=list[UserRead])
def list_users(organization_id: DbId, actor: CurrentUser, service: UserServiceDep) -> list[User]:
    return service.list_members(actor, organization_id)[1]


@router.post(
    "/organizations/{organization_id}/invitations",
    response_model=InvitationRead,
    status_code=status.HTTP_201_CREATED,
)
def invite_user(
    organization_id: DbId, data: InvitationCreate, actor: CurrentUser, service: InvitationServiceDep
) -> Invitation:
    return service.invite(actor, organization_id, data)


@router.post("/invitations/accept", response_model=UserRead)
def accept_invitation(data: InvitationAccept, service: InvitationServiceDep) -> User:
    return service.accept(data)


@router.patch(MEMBER + "/role", response_model=UserRead)
def change_role(
    organization_id: DbId,
    user_id: DbId,
    data: RoleChangeRequest,
    actor: CurrentUser,
    service: UserServiceDep,
) -> User:
    return service.change_role(actor, organization_id, user_id, data.role)


@router.post(MEMBER + "/deactivate", response_model=UserRead)
def deactivate_user(
    organization_id: DbId, user_id: DbId, actor: CurrentUser, service: UserServiceDep
) -> User:
    return service.deactivate(actor, organization_id, user_id)


@router.post(MEMBER + "/reactivate", response_model=UserRead)
def reactivate_user(
    organization_id: DbId, user_id: DbId, actor: CurrentUser, service: UserServiceDep
) -> User:
    return service.reactivate(actor, organization_id, user_id)
