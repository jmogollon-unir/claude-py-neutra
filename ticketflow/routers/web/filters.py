"""The ticket search form, shared by the ticket list and the export page."""

from typing import Any

from fastapi import Request

from ticketflow.models import Role, TicketPriority, TicketStatus, User
from ticketflow.schemas.ticket import SortDirection, TicketSort
from ticketflow.services.organizations import OrganizationService
from ticketflow.services.tickets import TicketService, is_staff

SORT_LABELS = {
    TicketSort.CREATED_AT: "Fecha de creación",
    TicketSort.UPDATED_AT: "Última actualización",
    TicketSort.CLOSED_AT: "Fecha de cierre",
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


def submitted_values(request: Request, fields) -> dict[str, str]:
    """HTML forms submit every field, so empty ones are dropped; unknown parameters are ignored."""
    return {
        name: value
        for name, value in request.query_params.items()
        if name in fields and value.strip()
    }


def filter_choices(
    user: User,
    tickets: TicketService,
    organizations: OrganizationService,
    organization_id: int | None = None,
) -> dict[str, Any]:
    """What the search form offers to this user."""
    agents, admin_organizations = [], []
    if user.role == Role.ADMIN:
        admin_organizations = organizations.list_all(user)
        ids = [organization_id] if organization_id else [item.id for item in admin_organizations]
        agents = [agent for item in ids for agent in tickets.assignable_agents(user, item)]
    elif is_staff(user):
        agents = tickets.assignable_agents(user, user.organization_id)
    return {
        "agents": agents,
        "organizations": admin_organizations,
        "sort_labels": SORT_LABELS,
        "directions": list(SortDirection),
        "priorities": list(TicketPriority),
        "statuses": list(TicketStatus),
    }
