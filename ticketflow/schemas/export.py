from enum import StrEnum
from typing import Annotated

from pydantic import AfterValidator, BaseModel, StringConstraints

from ticketflow.schemas.ticket import TicketFilters
from ticketflow.schemas.types import RecordId


class ExportFormat(StrEnum):
    CSV = "csv"
    PDF = "pdf"
    ZIP = "zip"


def _drop_extension(name: str) -> str:
    """Accept "informe.zip" as well as "informe": the extension follows the format."""
    stem, dot, extension = name.rpartition(".")
    return stem if dot and extension.lower() in list(ExportFormat) else name


# Letters, digits, spaces, "-", "_" and inner dots: nothing that can form a path or break a header.
FileName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=100, pattern=r"^[\w\- ]+(\.[\w\- ]+)*$"),
    AfterValidator(_drop_extension),
]
# Years 2000 to 2999.
Month = Annotated[str, StringConstraints(pattern=r"^2\d{3}-(0[1-9]|1[0-2])$")]


class TicketExportQuery(TicketFilters):
    format: ExportFormat
    filename: FileName | None = None


class MonthlyReportQuery(BaseModel):
    model_config = {"extra": "forbid"}

    month: Month
    organization_id: RecordId | None = None


class MonthlyReportExportQuery(MonthlyReportQuery):
    format: ExportFormat
    filename: FileName | None = None


class AgentSummary(BaseModel):
    organization_id: int
    organization_name: str
    # Both None for the tickets nobody is assigned to.
    agent_id: int | None
    agent_name: str | None
    opened: int
    closed: int


class MonthlyReport(BaseModel):
    month: str
    rows: list[AgentSummary]
    total_opened: int
    total_closed: int
