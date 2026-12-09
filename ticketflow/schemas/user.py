from datetime import datetime

from pydantic import BaseModel, ConfigDict, model_validator

from ticketflow.models import Role
from ticketflow.schemas.types import AssignableRole, Email, FullName, NewPassword


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: Role
    organization_id: int | None
    is_active: bool
    created_at: datetime


class RoleChangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: AssignableRole


class FixtureUser(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    full_name: FullName
    password: NewPassword
    role: Role
    organization: str | None = None
    is_active: bool = True

    @model_validator(mode="after")
    def _role_matches_organization(self) -> "FixtureUser":
        if self.role == Role.ADMIN and self.organization is not None:
            raise ValueError("A global administrator cannot belong to an organization")
        if self.role in (Role.ORG_ADMIN, Role.AGENT) and self.organization is None:
            raise ValueError(f"A user with role {self.role} needs an organization")
        return self
