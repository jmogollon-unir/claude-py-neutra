from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

from ticketflow.models import Role
from ticketflow.schemas.types import AssignableRole, Email, FullName, NewPassword


class InvitationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    role: AssignableRole


class InvitationAccept(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    full_name: FullName
    password: NewPassword


class InvitationRead(BaseModel):
    """The token is deliberately absent: it only travels to the invited address."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    organization_id: int
    email: str
    role: Role
    expires_at: datetime
