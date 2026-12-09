"""Dependencies shared by the API and the web panel."""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from ticketflow.services.auth import AuthService


async def get_session(request: Request) -> AsyncIterator[Session]:
    with request.app.state.database.session() as session:
        yield session


# The in-memory database has one connection, so requests take turns using it. Waiting does not
# occupy a worker thread. Always reuse this object: each new Depends() would have its own limit.
SessionDep = Annotated[Session, Depends(get_session, scope="function", max_concurrency=1)]


def get_auth_service(request: Request, session: SessionDep) -> AuthService:
    state = request.app.state
    return AuthService(session, state.settings, state.clock, state.password_hasher, state.email_sender)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]
