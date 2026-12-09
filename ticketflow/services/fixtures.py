"""Load the test data kept as JSON files."""

import json
from pathlib import Path

from pydantic import TypeAdapter
from sqlalchemy.orm import Session

from ticketflow.clock import Clock
from ticketflow.models import User
from ticketflow.repositories.users import UserRepository
from ticketflow.schemas.user import FixtureUser
from ticketflow.security import PasswordHasher


def load_fixtures(session: Session, fixtures_dir: Path, hasher: PasswordHasher, clock: Clock) -> None:
    users = UserRepository(session)
    if users.count():
        return
    raw = json.loads((fixtures_dir / "users.json").read_text(encoding="utf-8"))
    for item in TypeAdapter(list[FixtureUser]).validate_python(raw):
        users.add(
            User(
                email=item.email,
                full_name=item.full_name,
                password_hash=hasher.hash(item.password),
                role=item.role,
                created_at=clock.now(),
            )
        )
    session.commit()
