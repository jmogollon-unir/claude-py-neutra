"""Audit trail page for administrators."""

import json
from math import ceil
from urllib.parse import urlencode

from fastapi import APIRouter, Request, status

from ticketflow.labels import AUDIT_ACTION_LABELS
from ticketflow.models import AuditAction, Role
from ticketflow.routers.dependencies import AuditServiceDep, OrganizationServiceDep
from ticketflow.routers.web.common import WebUser, parse_form, render
from ticketflow.routers.web.filters import submitted_values
from ticketflow.schemas.audit import AuditQuery

router = APIRouter(prefix="/app/audit", include_in_schema=False)


@router.get("")
def audit_page(
    request: Request, user: WebUser, audit: AuditServiceDep, organizations: OrganizationServiceDep
):
    values = submitted_values(request, AuditQuery.model_fields)
    query, errors = parse_form(AuditQuery, **values)
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT if errors else status.HTTP_200_OK
    query = query or AuditQuery()
    entries, total = audit.search(user, query)

    def page_url(page: int) -> str:
        return "/app/audit?" + urlencode({**values, "page": page})

    return render(
        request,
        "audit.html",
        status_code,
        wide=True,
        user=user,
        errors=errors,
        values=values,
        query=query,
        entries=[(entry, json.dumps(entry.data, ensure_ascii=False)) for entry in entries],
        total=total,
        pages=max(1, ceil(total / query.page_size)),
        page_url=page_url,
        actions=list(AuditAction),
        action_labels=AUDIT_ACTION_LABELS,
        organizations=organizations.list_all(user) if user.role == Role.ADMIN else [],
    )
