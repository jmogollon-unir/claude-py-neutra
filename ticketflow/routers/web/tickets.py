"""Ticket list, creation and edition pages."""

from math import ceil
from typing import Annotated, Any
from urllib.parse import urlencode

from fastapi import APIRouter, Form, Request, status

from ticketflow.errors import DomainError
from ticketflow.models import Role, Ticket, TicketPriority, TicketStatus, User
from ticketflow.routers.dependencies import DbId, OrganizationServiceDep, TicketServiceDep
from ticketflow.routers.web.common import FormField, Protected, WebUser, parse_form, redirect, render
from ticketflow.schemas.ticket import (
    SortDirection,
    TicketAssignment,
    TicketCreate,
    TicketQuery,
    TicketSort,
    TicketStatusChange,
    TicketUpdate,
)
from ticketflow.services.organizations import OrganizationService
from ticketflow.services.tickets import TicketService, can_edit, is_staff

router = APIRouter(prefix="/app/tickets", include_in_schema=False)
SORT_LABELS = {
    TicketSort.CREATED_AT: "Fecha de creación",
    TicketSort.UPDATED_AT: "Última actualización",
    TicketSort.ID: "Número",
    TicketSort.TITLE: "Título",
    TicketSort.DESCRIPTION: "Descripción",
    TicketSort.PRIORITY: "Prioridad",
    TicketSort.STATUS: "Estado",
    TicketSort.CATEGORY: "Categoría",
    TicketSort.TAGS: "Etiquetas",
    TicketSort.CREATOR_NAME: "Creador",
    TicketSort.ASSIGNEE_NAME: "Agente",
    TicketSort.CREATOR_ID: "Identificador del creador",
    TicketSort.ASSIGNEE_ID: "Identificador del agente",
    TicketSort.ORGANIZATION_ID: "Organización",
}


def _split_tags(text: str) -> list[str]:
    return [tag for tag in (part.strip() for part in text.split(",")) if tag]


def _choices() -> dict[str, Any]:
    return {"priorities": list(TicketPriority), "statuses": list(TicketStatus)}


@router.get("")
def list_page(
    request: Request,
    user: WebUser,
    tickets: TicketServiceDep,
    organizations: OrganizationServiceDep,
    created: bool = False,
    updated: bool = False,
):
    # The search form sends every field, so empty ones are dropped; unknown parameters are ignored.
    values = {
        name: value
        for name, value in request.query_params.items()
        if name in TicketQuery.model_fields and value.strip()
    }
    query, errors = parse_form(TicketQuery, **values)
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT if errors else status.HTTP_200_OK
    query = query or TicketQuery()
    items, total = tickets.search(user, query)

    agents, admin_organizations = [], []
    if user.role == Role.ADMIN:
        admin_organizations = organizations.list_all(user)
        ids = [query.organization_id] if query.organization_id else [item.id for item in admin_organizations]
        agents = [agent for organization_id in ids for agent in tickets.assignable_agents(user, organization_id)]
    elif is_staff(user):
        agents = tickets.assignable_agents(user, user.organization_id)

    def page_url(page: int) -> str:
        return "/app/tickets?" + urlencode({**values, "page": page})

    notice = "Ticket creado." if created else "Ticket actualizado." if updated else None
    return render(
        request,
        "tickets.html",
        status_code,
        wide=True,
        notice=notice,
        errors=errors,
        user=user,
        tickets=items,
        total=total,
        query=query,
        values=values,
        pages=max(1, ceil(total / query.page_size)),
        page_url=page_url,
        agents=agents,
        organizations=admin_organizations,
        sort_labels=SORT_LABELS,
        directions=list(SortDirection),
        **_choices(),
    )


def _form_page(
    request: Request,
    user: User,
    tickets: TicketService,
    organizations: OrganizationService,
    ticket: Ticket | None,
    form: dict[str, str],
    status_code: int = status.HTTP_200_OK,
    errors: list[str] | None = None,
):
    agents, admin_organizations = [], []
    if ticket is not None and is_staff(user):
        agents = tickets.assignable_agents(user, ticket.organization_id)
        # Keep showing whoever has it, even if they can no longer be chosen again.
        if ticket.assignee and ticket.assignee not in agents:
            agents.append(ticket.assignee)
    if ticket is None and user.role == Role.ADMIN:
        admin_organizations = [item for item in organizations.list_all(user) if item.is_active]
    return render(
        request,
        "ticket_form.html",
        status_code,
        user=user,
        ticket=ticket,
        form=form,
        errors=errors,
        agents=agents,
        organizations=admin_organizations,
        staff=is_staff(user),
        editable=ticket is None or can_edit(user, ticket),
        **_choices(),
    )


@router.get("/new")
def new_page(
    request: Request, user: WebUser, tickets: TicketServiceDep, organizations: OrganizationServiceDep
):
    # Rejects users without an organization before showing a form they cannot send.
    tickets.search(user, TicketQuery(page_size=1))
    form = {"priority": TicketPriority.MEDIUM.value, "category": "general"}
    return _form_page(request, user, tickets, organizations, None, form)


@router.post("/new", dependencies=Protected)
def create(
    request: Request,
    user: WebUser,
    tickets: TicketServiceDep,
    organizations: OrganizationServiceDep,
    title: FormField = "",
    description: FormField = "",
    priority: FormField = "",
    category: FormField = "",
    tags: FormField = "",
    organization_id: FormField = "",
):
    form = {
        "title": title,
        "description": description,
        "priority": priority,
        "category": category,
        "tags": tags,
        "organization_id": organization_id,
    }
    values = {**form, "tags": _split_tags(tags), "organization_id": organization_id or None}
    data, errors = parse_form(TicketCreate, **values)
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    if data is not None:
        try:
            tickets.create(user, data)
            return redirect("/app/tickets?created=1")
        except DomainError as error:
            errors, status_code = [error.message], error.status_code
    return _form_page(request, user, tickets, organizations, None, form, status_code, errors)


def _form_of(ticket: Ticket) -> dict[str, str]:
    return {
        "title": ticket.title,
        "description": ticket.description,
        "priority": ticket.priority.value,
        "category": ticket.category,
        "tags": ", ".join(ticket.tags),
        "status": ticket.status.value,
        "assignee_id": str(ticket.assignee_id or ""),
    }


@router.get("/{ticket_id}/edit")
def edit_page(
    request: Request,
    ticket_id: DbId,
    user: WebUser,
    tickets: TicketServiceDep,
    organizations: OrganizationServiceDep,
):
    ticket = tickets.get(user, ticket_id)
    return _form_page(request, user, tickets, organizations, ticket, _form_of(ticket))


@router.post("/{ticket_id}/edit", dependencies=Protected)
def edit(
    request: Request,
    ticket_id: DbId,
    user: WebUser,
    tickets: TicketServiceDep,
    organizations: OrganizationServiceDep,
    title: FormField = "",
    description: FormField = "",
    priority: FormField = "",
    category: FormField = "",
    tags: FormField = "",
    new_status: Annotated[str, Form(alias="status")] = "",
    assignee_id: Annotated[str | None, Form()] = None,
):
    ticket = tickets.get(user, ticket_id)
    form = {
        "title": title,
        "description": description,
        "priority": priority,
        "category": category,
        "tags": tags,
        "status": new_status or ticket.status.value,
        "assignee_id": str(ticket.assignee_id or "") if assignee_id is None else assignee_id,
    }
    changes, errors = parse_form(
        TicketUpdate,
        title=title,
        description=description,
        priority=priority,
        category=category,
        tags=_split_tags(tags),
    )
    status_change = assignment = None
    # Only what differs is sent on, so saving the text of a ticket does not revalidate its assignee.
    if new_status and new_status != ticket.status.value:
        status_change, status_errors = parse_form(TicketStatusChange, status=new_status)
        errors += status_errors
    if assignee_id is not None and assignee_id != str(ticket.assignee_id or ""):
        assignment, assignee_errors = parse_form(TicketAssignment, assignee_id=assignee_id or None)
        errors += assignee_errors
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    if not errors:
        try:
            tickets.edit(
                user,
                ticket_id,
                changes=changes,
                status=status_change.status if status_change else None,
                assignment=assignment,
            )
            return redirect("/app/tickets?updated=1")
        except DomainError as error:
            errors, status_code = [error.message], error.status_code
    return _form_page(request, user, tickets, organizations, ticket, form, status_code, errors)
