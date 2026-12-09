"""Dependencies shared by the API and the web panel."""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Path, Request
from sqlalchemy.orm import Session

from ticketflow.services.auth import AuthService
from ticketflow.services.invitations import InvitationService
from ticketflow.services.organizations import OrganizationService
from ticketflow.services.users import UserService

# Largest id SQLite can hold; anything bigger is a validation error instead of a crash.
MAX_ID = 2**63 - 1
DbId = Annotated[int, Path(ge=1, le=MAX_ID)]


async def get_session(request: Request) -> AsyncIterator[Session]:
    with request.app.state.database.session() as session:
        yield session


# The in-memory database has one connection, so requests take turns using it. Waiting does not
# occupy a worker thread. Always reuse this object: each new Depends() would have its own limit.
SessionDep = Annotated[Session, Depends(get_session, scope="function", max_concurrency=1)]


def get_auth_service(request: Request, session: SessionDep) -> AuthService:
    state = request.app.state
    return AuthService(session, state.settings, state.clock, state.password_hasher, state.email_sender)


def get_invitation_service(request: Request, session: SessionDep) -> InvitationService:
    state = request.app.state
    return InvitationService(session, state.settings, state.clock, state.password_hasher, state.email_sender)


def get_organization_service(request: Request, session: SessionDep) -> OrganizationService:
    return OrganizationService(session, request.app.state.clock)


def get_user_service(request: Request, session: SessionDep) -> UserService:
    return UserService(session, request.app.state.clock)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]
InvitationServiceDep = Annotated[InvitationService, Depends(get_invitation_service)]
OrganizationServiceDep = Annotated[OrganizationService, Depends(get_organization_service)]
UserServiceDep = Annotated[UserService, Depends(get_user_service)]
