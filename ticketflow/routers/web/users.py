"""User list, invitation form and invitation acceptance pages."""

from typing import Annotated, Any

from fastapi import APIRouter, Form, Query, Request, status

from ticketflow.errors import DomainError, Forbidden
from ticketflow.models import Role, User
from ticketflow.routers.dependencies import (
    MAX_ID,
    InvitationServiceDep,
    OrganizationServiceDep,
    UserServiceDep,
)
from ticketflow.routers.web.common import FormField, Protected, WebUser, parse_form, redirect, render
from ticketflow.schemas.invitation import InvitationAccept, InvitationCreate
from ticketflow.services.users import UserService

router = APIRouter(prefix="/app", include_in_schema=False)
OrganizationId = Annotated[int | None, Query(ge=1, le=MAX_ID)]
ASSIGNABLE_ROLES = [Role.CLIENT, Role.AGENT, Role.ORG_ADMIN]


def _users_page(
    request: Request,
    user: User,
    users: UserService,
    organization_id: int,
    status_code: int = status.HTTP_200_OK,
    **context: Any,
):
    organization, members = users.list_members(user, organization_id)
    return render(
        request,
        "users.html",
        status_code,
        wide=True,
        user=user,
        organization=organization,
        members=members,
        assignable_roles=ASSIGNABLE_ROLES,
        **context,
    )


@router.get("/users")
def users_page(
    request: Request,
    user: WebUser,
    users: UserServiceDep,
    organizations: OrganizationServiceDep,
    organization_id: OrganizationId = None,
    invited: bool = False,
):
    if organization_id is None:
        if user.role == Role.ADMIN:
            return render(request, "organizations.html", organizations=organizations.list_all(user))
        if user.organization_id is None:
            raise Forbidden
        organization_id = user.organization_id
    notice = "Invitación enviada." if invited else None
    return _users_page(request, user, users, organization_id, notice=notice)


@router.post("/users/invite", dependencies=Protected)
def invite(
    request: Request,
    user: WebUser,
    users: UserServiceDep,
    invitations: InvitationServiceDep,
    organization_id: Annotated[int | None, Form(ge=1, le=MAX_ID)] = None,
    email: FormField = "",
    role: FormField = "",
):
    if organization_id is None:
        raise Forbidden
    data, errors = parse_form(InvitationCreate, email=email, role=role)
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    if data is not None:
        try:
            invitations.invite(user, organization_id, data)
            return redirect(f"/app/users?organization_id={organization_id}&invited=1")
        except DomainError as error:
            errors, status_code = [error.message], error.status_code
    # Listing checks the permissions again, so a forbidden request still gets the error page.
    return _users_page(
        request, user, users, organization_id, status_code, errors=errors, email=email, selected_role=role
    )


@router.get("/invitations/accept")
def accept_page(request: Request, invitations: InvitationServiceDep, token: str = ""):
    invitation = invitations.find_pending(token)
    return render(request, "accept_invitation.html", invitation=invitation, token=token)


@router.post("/invitations/accept", dependencies=Protected)
def accept(
    request: Request,
    invitations: InvitationServiceDep,
    token: FormField = "",
    full_name: FormField = "",
    password: FormField = "",
):
    data, errors = parse_form(InvitationAccept, token=token, full_name=full_name, password=password)
    if data is None:
        invitation = invitations.find_pending(token)
        return render(
            request,
            "accept_invitation.html",
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            errors=errors,
            invitation=invitation,
            token=token,
            full_name=full_name,
        )
    invitations.accept(data)
    return redirect("/app/login?activated=1")
