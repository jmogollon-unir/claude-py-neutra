from datetime import date, datetime
from enum import StrEnum
from typing import Annotated

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationInfo,
    field_validator,
    model_validator,
)

from ticketflow.models import TicketPriority, TicketStatus
from ticketflow.schemas.types import RecordId

def _unix_newlines(value: object) -> object:
    """Browsers send the line breaks of a textarea as CRLF; keep one form so equal texts compare equal."""
    return value.replace("\r\n", "\n").replace("\r", "\n") if isinstance(value, str) else value


Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Description = Annotated[
    str,
    BeforeValidator(_unix_newlines),
    StringConstraints(strip_whitespace=True, min_length=1, max_length=10_000),
]
Category = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=1, max_length=60)]
Tag = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=1, max_length=40)]
Tags = Annotated[list[Tag], Field(max_length=10)]


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TicketCreate(_Request):
    # Required for the global administrator; everyone else creates in their own organization.
    organization_id: RecordId | None = None
    title: Title
    description: Description
    priority: TicketPriority = TicketPriority.MEDIUM
    category: Category = "general"
    tags: Tags = []


class TicketUpdate(_Request):
    """Partial update: only the fields that are sent change, and none of them can be null."""

    title: Title = None
    description: Description = None
    priority: TicketPriority = None
    category: Category = None
    tags: Tags = None


class TicketStatusChange(_Request):
    status: TicketStatus


class TicketAssignment(_Request):
    # None leaves the ticket unassigned.
    assignee_id: RecordId | None


class TicketRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    organization_id: int
    title: str
    description: str
    priority: TicketPriority
    status: TicketStatus
    category: str
    tags: list[str]
    creator_id: int
    creator_name: str
    assignee_id: int | None
    assignee_name: str | None
    created_at: datetime
    updated_at: datetime
    closed_at: datetime | None


class TicketSort(StrEnum):
    """The fields a listing can be sorted by: every field of TicketRead."""

    ID = "id"
    ORGANIZATION_ID = "organization_id"
    TITLE = "title"
    DESCRIPTION = "description"
    PRIORITY = "priority"
    STATUS = "status"
    CATEGORY = "category"
    TAGS = "tags"
    CREATOR_ID = "creator_id"
    CREATOR_NAME = "creator_name"
    ASSIGNEE_ID = "assignee_id"
    ASSIGNEE_NAME = "assignee_name"
    CREATED_AT = "created_at"
    UPDATED_AT = "updated_at"
    CLOSED_AT = "closed_at"


class SortDirection(StrEnum):
    ASC = "asc"
    DESC = "desc"


class TicketFilters(_Request):
    """Which tickets and in what order. Shared by the listing and the exports."""

    q: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    status: TicketStatus | None = None
    priority: TicketPriority | None = None
    category: Category | None = None
    tag: Tag | None = None
    assignee_id: RecordId | None = None
    organization_id: RecordId | None = None
    # Creation dates in UTC, both included.
    created_from: date | None = None
    created_to: date | None = None
    sort: TicketSort = TicketSort.CREATED_AT
    dir: SortDirection = SortDirection.DESC

    @field_validator("created_to")
    @classmethod
    def _range_is_ordered(cls, value: date | None, info: ValidationInfo) -> date | None:
        start = info.data.get("created_from")
        if value is not None and start is not None and value < start:
            raise ValueError("created_to cannot be earlier than created_from")
        return value


class TicketQuery(TicketFilters):
    page: int = Field(default=1, ge=1, le=1_000_000)
    page_size: int = Field(default=20, ge=1, le=100)


class TicketPage(BaseModel):
    items: list[TicketRead]
    total: int
    page: int
    page_size: int
    pages: int


class StatusCounts(BaseModel):
    open: int = 0
    in_progress: int = 0
    on_hold: int = 0
    resolved: int = 0
    closed: int = 0
    total: int = 0


class FixtureTicket(_Request):
    organization: str
    title: Title
    description: Description
    priority: TicketPriority
    status: TicketStatus
    category: Category
    tags: Tags = []
    creator: str
    assignee: str | None = None
    created_at: datetime
    closed_at: datetime | None = None

    @model_validator(mode="after")
    def _closing_date_matches_status(self) -> "FixtureTicket":
        if (self.status == TicketStatus.CLOSED) != (self.closed_at is not None):
            raise ValueError("closed_at is required for closed tickets and only for them")
        return self
