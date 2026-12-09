from math import ceil
from typing import Annotated

from fastapi import APIRouter, Query

from ticketflow.routers.api.dependencies import CurrentUser
from ticketflow.routers.dependencies import AuditServiceDep, NotificationServiceDep
from ticketflow.schemas.audit import AuditEntryRead, AuditPage, AuditQuery
from ticketflow.schemas.notification import NotificationPage, NotificationQuery, NotificationRead

router = APIRouter(prefix="/api/v1")


@router.get("/audit", response_model=AuditPage, tags=["audit"])
def search_audit(
    query: Annotated[AuditQuery, Query()], actor: CurrentUser, service: AuditServiceDep
) -> AuditPage:
    entries, total = service.search(actor, query)
    return AuditPage(
        items=[AuditEntryRead.model_validate(entry) for entry in entries],
        total=total,
        page=query.page,
        page_size=query.page_size,
        pages=ceil(total / query.page_size),
    )


@router.get("/notifications", response_model=NotificationPage, tags=["notifications"])
def list_notifications(
    query: Annotated[NotificationQuery, Query()], actor: CurrentUser, service: NotificationServiceDep
) -> NotificationPage:
    notifications, total = service.list_for(actor, query.page, query.page_size)
    return NotificationPage(
        items=[NotificationRead.model_validate(item) for item in notifications],
        total=total,
        page=query.page,
        page_size=query.page_size,
        pages=ceil(total / query.page_size),
    )
