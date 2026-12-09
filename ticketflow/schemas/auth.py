from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

from ticketflow.schemas.types import Email, FullName, NewPassword


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RegisterRequest(_Request):
    # No role field: self-registration always creates a client.
    email: Email
    full_name: FullName
    password: NewPassword


class LoginRequest(_Request):
    email: Email
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]


class PasswordRecoveryRequest(_Request):
    email: Email


class PasswordResetRequest(_Request):
    email: Email
    code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=32)]
    new_password: NewPassword


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class MessageResponse(BaseModel):
    message: str
