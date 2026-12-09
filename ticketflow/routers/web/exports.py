"""Export page. Its forms only read data, so they use GET and need no CSRF token."""

from fastapi import APIRouter, Request, status

from ticketflow.errors import DomainError
from ticketflow.models import User
from ticketflow.routers.dependencies import (
    ExportServiceDep,
    OrganizationServiceDep,
    TicketServiceDep,
)
from ticketflow.routers.downloads import download
from ticketflow.routers.web.common import WebUser, parse_form, render
from ticketflow.routers.web.filters import filter_choices, submitted_values
from ticketflow.schemas.export import ExportFormat, MonthlyReportExportQuery, TicketExportQuery
from ticketflow.schemas.ticket import TicketQuery
from ticketflow.services.organizations import OrganizationService
from ticketflow.services.tickets import TicketService

router = APIRouter(prefix="/app/export", include_in_schema=False)


def _export_page(
    request: Request,
    user: User,
    tickets: TicketService,
    organizations: OrganizationService,
    values: dict[str, str],
    status_code: int = status.HTTP_200_OK,
    errors: list[str] | None = None,
):
    return render(
        request,
        "export.html",
        status_code,
        wide=True,
        user=user,
        values=values,
        errors=errors,
        formats=list(ExportFormat),
        current_month=f"{request.app.state.clock.now():%Y-%m}",
        **filter_choices(user, tickets, organizations),
    )


@router.get("")
def export_page(
    request: Request, user: WebUser, tickets: TicketServiceDep, organizations: OrganizationServiceDep
):
    # Rejects users without an organization before showing a form they cannot use.
    tickets.search(user, TicketQuery(page_size=1))
    # The ticket list links here with the filters it is showing.
    values = submitted_values(request, TicketExportQuery.model_fields)
    return _export_page(request, user, tickets, organizations, values)


@router.get("/tickets")
def export_tickets(
    request: Request,
    user: WebUser,
    exports: ExportServiceDep,
    tickets: TicketServiceDep,
    organizations: OrganizationServiceDep,
):
    values = submitted_values(request, TicketExportQuery.model_fields)
    query, errors = parse_form(TicketExportQuery, **values)
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    if query is not None:
        try:
            return download(exports.tickets(user, query))
        except DomainError as error:
            errors, status_code = [error.message], error.status_code
    return _export_page(request, user, tickets, organizations, values, status_code, errors)


@router.get("/monthly")
def export_monthly(
    request: Request,
    user: WebUser,
    exports: ExportServiceDep,
    tickets: TicketServiceDep,
    organizations: OrganizationServiceDep,
):
    values = submitted_values(request, MonthlyReportExportQuery.model_fields)
    query, errors = parse_form(MonthlyReportExportQuery, **values)
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    if query is not None:
        # Permission errors end up on the error page.
        return download(exports.monthly_report(user, query))
    return _export_page(request, user, tickets, organizations, values, status_code, errors)
