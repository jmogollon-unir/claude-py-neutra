"""Load the test data kept as JSON files."""

import json
from pathlib import Path

from pydantic import TypeAdapter
from sqlalchemy.orm import Session

from ticketflow.clock import Clock
from ticketflow.models import Organization, Role, Ticket, User
from ticketflow.repositories.organizations import OrganizationRepository
from ticketflow.repositories.tickets import TicketRepository
from ticketflow.repositories.users import UserRepository
from ticketflow.schemas.organization import FixtureOrganization
from ticketflow.schemas.ticket import FixtureTicket
from ticketflow.schemas.user import FixtureUser
from ticketflow.security import PasswordHasher


def load_fixtures(session: Session, fixtures_dir: Path, hasher: PasswordHasher, clock: Clock) -> None:
    users = UserRepository(session)
    if users.count():
        return
    organizations = OrganizationRepository(session)
    by_name: dict[str, Organization] = {}
    for item in _read(fixtures_dir / "organizations.json", FixtureOrganization):
        organization = Organization(
            name=item.name, name_key=item.name.casefold(), is_active=item.is_active, created_at=clock.now()
        )
        organizations.add(organization)
        by_name[item.name] = organization
    for item in _read(fixtures_dir / "users.json", FixtureUser):
        if item.organization is not None and item.organization not in by_name:
            raise ValueError(f"Unknown organization in users.json: {item.organization}")
        users.add(
            User(
                email=item.email,
                full_name=item.full_name,
                password_hash=hasher.hash(item.password),
                role=item.role,
                organization=by_name.get(item.organization),
                is_active=item.is_active,
                created_at=clock.now(),
            )
        )
    _load_tickets(session, fixtures_dir, users, by_name)
    session.commit()


def _load_tickets(
    session: Session, fixtures_dir: Path, users: UserRepository, organizations: dict[str, Organization]
) -> None:
    tickets = TicketRepository(session)
    for item in _read(fixtures_dir / "tickets.json", FixtureTicket):
        organization = organizations.get(item.organization)
        creator = users.get_by_email(item.creator)
        assignee = users.get_by_email(item.assignee) if item.assignee else None
        if organization is None or creator is None or creator.organization is not organization:
            raise ValueError(f"The creator of ticket {item.title!r} is not in its organization")
        if item.assignee and (
            assignee is None or assignee.organization is not organization or assignee.role != Role.AGENT
        ):
            raise ValueError(f"The assignee of ticket {item.title!r} is not an agent of its organization")
        ticket = Ticket(
            organization_id=organization.id,
            title=item.title,
            description=item.description,
            priority=item.priority,
            status=item.status,
            category=item.category,
            creator=creator,
            assignee=assignee,
            created_at=item.created_at,
            updated_at=item.closed_at or item.created_at,
            closed_at=item.closed_at,
        )
        ticket.set_tags(item.tags)
        tickets.add(ticket)


def _read[T](path: Path, schema: type[T]) -> list[T]:
    return TypeAdapter(list[schema]).validate_python(json.loads(path.read_text(encoding="utf-8")))
