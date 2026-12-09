from math import ceil
from typing import Annotated

from fastapi import APIRouter, Query, status

from ticketflow.models import Ticket
from ticketflow.routers.api.dependencies import CurrentUser
from ticketflow.routers.dependencies import DbId, TicketServiceDep
from ticketflow.schemas.ticket import (
    StatusCounts,
    TicketAssignment,
    TicketCreate,
    TicketPage,
    TicketQuery,
    TicketRead,
    TicketStatusChange,
    TicketUpdate,
)
from ticketflow.schemas.types import RecordId

router = APIRouter(prefix="/api/v1/tickets", tags=["tickets"])


@router.post("", response_model=TicketRead, status_code=status.HTTP_201_CREATED)
def create_ticket(data: TicketCreate, actor: CurrentUser, service: TicketServiceDep) -> Ticket:
    return service.create(actor, data)


@router.get("", response_model=TicketPage)
def list_tickets(
    query: Annotated[TicketQuery, Query()], actor: CurrentUser, service: TicketServiceDep
) -> TicketPage:
    tickets, total = service.search(actor, query)
    return TicketPage(
        items=[TicketRead.model_validate(ticket) for ticket in tickets],
        total=total,
        page=query.page,
        page_size=query.page_size,
        pages=ceil(total / query.page_size),
    )


# Declared before "/{ticket_id}" so the path is not read as an id.
@router.get("/status-counts", response_model=StatusCounts)
def count_tickets_by_status(
    actor: CurrentUser, service: TicketServiceDep, organization_id: RecordId | None = None
) -> StatusCounts:
    return service.count_by_status(actor, organization_id)


@router.get("/{ticket_id}", response_model=TicketRead)
def get_ticket(ticket_id: DbId, actor: CurrentUser, service: TicketServiceDep) -> Ticket:
    return service.get(actor, ticket_id)


@router.patch("/{ticket_id}", response_model=TicketRead)
def update_ticket(
    ticket_id: DbId, data: TicketUpdate, actor: CurrentUser, service: TicketServiceDep
) -> Ticket:
    return service.edit(actor, ticket_id, changes=data)


@router.put("/{ticket_id}/status", response_model=TicketRead)
def change_ticket_status(
    ticket_id: DbId, data: TicketStatusChange, actor: CurrentUser, service: TicketServiceDep
) -> Ticket:
    return service.edit(actor, ticket_id, status=data.status)


@router.put("/{ticket_id}/assignee", response_model=TicketRead)
def assign_ticket(
    ticket_id: DbId, data: TicketAssignment, actor: CurrentUser, service: TicketServiceDep
) -> Ticket:
    return service.edit(actor, ticket_id, assignment=data)


@router.delete("/{ticket_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_ticket(ticket_id: DbId, actor: CurrentUser, service: TicketServiceDep) -> None:
    service.delete(actor, ticket_id)
