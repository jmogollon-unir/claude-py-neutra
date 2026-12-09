"""Load the test data kept as JSON files."""

import json
from pathlib import Path

from pydantic import TypeAdapter
from sqlalchemy.orm import Session

from ticketflow.clock import Clock
from ticketflow.models import Organization, User
from ticketflow.repositories.organizations import OrganizationRepository
from ticketflow.repositories.users import UserRepository
from ticketflow.schemas.organization import FixtureOrganization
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
    session.commit()


def _read[T](path: Path, schema: type[T]) -> list[T]:
    return TypeAdapter(list[schema]).validate_python(json.loads(path.read_text(encoding="utf-8")))
