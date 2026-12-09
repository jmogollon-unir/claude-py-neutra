"""Bearer token authentication for the REST API."""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ticketflow.errors import NotAuthenticated
from ticketflow.models import AuthSession, User
from ticketflow.routers.dependencies import AuthServiceDep

bearer = HTTPBearer(auto_error=False)


def get_current_auth(
    service: AuthServiceDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> tuple[User, AuthSession]:
    if credentials is None:
        raise NotAuthenticated
    return service.authenticate(credentials.credentials)


CurrentAuth = Annotated[tuple[User, AuthSession], Depends(get_current_auth)]


def get_current_user(current: CurrentAuth) -> User:
    return current[0]


CurrentUser = Annotated[User, Depends(get_current_user)]
