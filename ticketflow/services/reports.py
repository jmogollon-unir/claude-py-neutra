"""Monthly summary of the tickets opened and closed per agent."""

from datetime import UTC, datetime

from sqlalchemy.orm import Session

from ticketflow.errors import Forbidden, OrganizationNotFound
from ticketflow.models import Organization, Role, User
from ticketflow.repositories.organizations import OrganizationRepository
from ticketflow.repositories.tickets import TicketRepository
from ticketflow.repositories.users import UserRepository
from ticketflow.schemas.export import AgentSummary, MonthlyReport
from ticketflow.services.tickets import is_staff, scope_of


class ReportService:
    def __init__(self, session: Session) -> None:
        self._tickets = TicketRepository(session)
        self._users = UserRepository(session)
        self._organizations = OrganizationRepository(session)

    def monthly(self, actor: User, month: str, organization_id: int | None = None) -> MonthlyReport:
        scope = scope_of(actor)
        # It measures the work of the support team, so it is not for clients.
        if not is_staff(actor):
            raise Forbidden
        start, end = _month_bounds(month)
        rows = []
        for organization in self._organizations_in_report(scope.organization_id, organization_id):
            rows += self._rows(organization, start, end)
        return MonthlyReport(
            month=month,
            rows=rows,
            total_opened=sum(row.opened for row in rows),
            total_closed=sum(row.closed for row in rows),
        )

    def _organizations_in_report(self, own_id: int | None, requested_id: int | None) -> list[Organization]:
        if own_id is not None and requested_id not in (None, own_id):
            raise OrganizationNotFound
        wanted_id = own_id or requested_id
        if wanted_id is None:
            return self._organizations.list_all()
        organization = self._organizations.get(wanted_id)
        if organization is None:
            raise OrganizationNotFound
        return [organization]

    def _rows(self, organization: Organization, start: datetime, end: datetime) -> list[AgentSummary]:
        opened = self._tickets.count_opened_by_assignee(organization.id, start, end)
        closed = self._tickets.count_closed_by_assignee(organization.id, start, end)
        # Every active agent appears, plus anyone else who has tickets in the month.
        people = {
            user.id: user.full_name
            for user in self._users.list_by_organization(organization.id)
            if (user.role == Role.AGENT and user.is_active) or user.id in opened or user.id in closed
        }
        ordered = sorted(people.items(), key=lambda person: (person[1].casefold(), person[0]))
        if None in opened or None in closed:
            ordered.append((None, None))
        return [
            AgentSummary(
                organization_id=organization.id,
                organization_name=organization.name,
                agent_id=agent_id,
                agent_name=name,
                opened=opened.get(agent_id, 0),
                closed=closed.get(agent_id, 0),
            )
            for agent_id, name in ordered
        ]


def _month_bounds(month: str) -> tuple[datetime, datetime]:
    """First instant of the month and of the following one, in UTC."""
    year, number = map(int, month.split("-"))
    end = datetime(year + number // 12, number % 12 + 1, 1, tzinfo=UTC)
    return datetime(year, number, 1, tzinfo=UTC), end
