from datetime import datetime

from pydantic import BaseModel, ConfigDict

from ticketflow.models import Role
from ticketflow.schemas.types import Email, FullName, NewPassword


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: Role
    created_at: datetime


class FixtureUser(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: Email
    full_name: FullName
    password: NewPassword
    role: Role
