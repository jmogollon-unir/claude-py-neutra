from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints, ValidationInfo, field_validator

from ticketflow.models import AuditAction
from ticketflow.schemas.types import RecordId


class AuditQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: AuditAction | None = None
    # Email of whoever did it.
    actor: Annotated[str, StringConstraints(strip_whitespace=True, max_length=254), AfterValidator(str.lower)] | None = None
    entity_type: Literal["user", "organization", "ticket"] | None = None
    entity_id: RecordId | None = None
    organization_id: RecordId | None = None
    # Dates in UTC, both included.
    date_from: date | None = None
    date_to: date | None = None
    page: int = Field(default=1, ge=1, le=1_000_000)
    page_size: int = Field(default=50, ge=1, le=100)

    @field_validator("date_to")
    @classmethod
    def _range_is_ordered(cls, value: date | None, info: ValidationInfo) -> date | None:
        start = info.data.get("date_from")
        if value is not None and start is not None and value < start:
            raise ValueError("date_to cannot be earlier than date_from")
        return value


class AuditEntryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    occurred_at: datetime
    action: AuditAction
    actor_id: int | None
    actor_email: str | None
    organization_id: int | None
    entity_type: str | None
    entity_id: int | None
    data: dict[str, Any]


class AuditPage(BaseModel):
    items: list[AuditEntryRead]
    total: int
    page: int
    page_size: int
    pages: int
