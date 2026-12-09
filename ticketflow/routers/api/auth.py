from fastapi import APIRouter, Response, status

from ticketflow.models import User
from ticketflow.routers.api.dependencies import CurrentAuth, CurrentUser
from ticketflow.routers.dependencies import AuthServiceDep
from ticketflow.schemas.auth import (
    LoginRequest,
    MessageResponse,
    PasswordRecoveryRequest,
    PasswordResetRequest,
    RegisterRequest,
    TokenResponse,
)
from ticketflow.schemas.user import UserRead

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(data: RegisterRequest, service: AuthServiceDep) -> User:
    return service.register(data)


@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, service: AuthServiceDep, response: Response) -> TokenResponse:
    response.headers["Cache-Control"] = "no-store"
    return service.login(data)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(current: CurrentAuth, service: AuthServiceDep) -> None:
    service.logout(current[1])


@router.get("/me", response_model=UserRead)
def me(user: CurrentUser) -> User:
    return user


@router.post("/password-recovery", response_model=MessageResponse, status_code=status.HTTP_202_ACCEPTED)
def request_password_recovery(data: PasswordRecoveryRequest, service: AuthServiceDep) -> MessageResponse:
    service.request_password_reset(data.email)
    return MessageResponse(message="Si existe una cuenta con ese correo, recibirás un código de recuperación.")


@router.post("/password-recovery/confirm", status_code=status.HTTP_204_NO_CONTENT)
def confirm_password_recovery(data: PasswordResetRequest, service: AuthServiceDep) -> None:
    service.reset_password(data)
