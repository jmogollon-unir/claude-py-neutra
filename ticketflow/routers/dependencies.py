"""Dependencies shared by the API and the web panel."""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Path, Request
from sqlalchemy.orm import Session

from ticketflow.schemas.types import MAX_ID
from ticketflow.services.audit import AuditService
from ticketflow.services.auth import AuthService
from ticketflow.services.exports import ExportService
from ticketflow.services.invitations import InvitationService
from ticketflow.services.notifications import NotificationService
from ticketflow.services.organizations import OrganizationService
from ticketflow.services.reports import ReportService
from ticketflow.services.tickets import TicketService
from ticketflow.services.users import UserService

DbId = Annotated[int, Path(ge=1, le=MAX_ID)]


async def get_session(request: Request) -> AsyncIterator[Session]:
    with request.app.state.database.session() as session:
        yield session


# The in-memory database has one connection, so requests take turns using it. Waiting does not
# occupy a worker thread. Always reuse this object: each new Depends() would have its own limit.
SessionDep = Annotated[Session, Depends(get_session, scope="function", max_concurrency=1)]


def get_audit_service(session: SessionDep) -> AuditService:
    return AuditService(session)


def get_notification_service(session: SessionDep) -> NotificationService:
    return NotificationService(session)


def get_auth_service(request: Request, session: SessionDep) -> AuthService:
    state = request.app.state
    return AuthService(session, state.settings, state.clock, state.password_hasher, state.email_sender)


def get_export_service(request: Request, session: SessionDep) -> ExportService:
    state = request.app.state
    return ExportService(session, state.clock, state.settings.export_max_rows)


def get_report_service(session: SessionDep) -> ReportService:
    return ReportService(session)


def get_invitation_service(request: Request, session: SessionDep) -> InvitationService:
    state = request.app.state
    return InvitationService(session, state.settings, state.clock, state.password_hasher, state.email_sender)


def get_organization_service(request: Request, session: SessionDep) -> OrganizationService:
    return OrganizationService(session, request.app.state.clock)


def get_ticket_service(request: Request, session: SessionDep) -> TicketService:
    state = request.app.state
    return TicketService(session, state.clock, state.email_sender)


def get_user_service(request: Request, session: SessionDep) -> UserService:
    return UserService(session, request.app.state.clock)


AuditServiceDep = Annotated[AuditService, Depends(get_audit_service)]
AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]
NotificationServiceDep = Annotated[NotificationService, Depends(get_notification_service)]
ExportServiceDep = Annotated[ExportService, Depends(get_export_service)]
ReportServiceDep = Annotated[ReportService, Depends(get_report_service)]
InvitationServiceDep = Annotated[InvitationService, Depends(get_invitation_service)]
OrganizationServiceDep = Annotated[OrganizationService, Depends(get_organization_service)]
TicketServiceDep = Annotated[TicketService, Depends(get_ticket_service)]
UserServiceDep = Annotated[UserService, Depends(get_user_service)]
