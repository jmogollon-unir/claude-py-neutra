from datetime import datetime

from pydantic import BaseModel, ConfigDict

from ticketflow.schemas.types import OrganizationName


class OrganizationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: OrganizationName


class OrganizationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    is_active: bool
    created_at: datetime


class FixtureOrganization(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: OrganizationName
    is_active: bool = True
