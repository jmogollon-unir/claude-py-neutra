from typing import Annotated

from fastapi import APIRouter, Query
from fastapi.responses import Response

from ticketflow.routers.api.dependencies import CurrentUser
from ticketflow.routers.dependencies import ExportServiceDep, ReportServiceDep
from ticketflow.routers.downloads import download
from ticketflow.schemas.export import (
    MonthlyReport,
    MonthlyReportExportQuery,
    MonthlyReportQuery,
    TicketExportQuery,
)

router = APIRouter(prefix="/api/v1", tags=["reports"])
FILE_RESPONSE = {200: {"content": {"text/csv": {}, "application/pdf": {}, "application/zip": {}}}}


@router.get("/exports/tickets", response_class=Response, responses=FILE_RESPONSE)
def export_tickets(
    query: Annotated[TicketExportQuery, Query()], actor: CurrentUser, service: ExportServiceDep
) -> Response:
    return download(service.tickets(actor, query))


@router.get("/reports/monthly", response_model=MonthlyReport)
def monthly_report(
    query: Annotated[MonthlyReportQuery, Query()], actor: CurrentUser, service: ReportServiceDep
) -> MonthlyReport:
    return service.monthly(actor, query.month, query.organization_id)


@router.get("/reports/monthly/export", response_class=Response, responses=FILE_RESPONSE)
def export_monthly_report(
    query: Annotated[MonthlyReportExportQuery, Query()], actor: CurrentUser, service: ExportServiceDep
) -> Response:
    return download(service.monthly_report(actor, query))
