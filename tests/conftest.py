import re
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from ticketflow.clock import Clock
from ticketflow.config import Settings
from ticketflow.main import create_app
from ticketflow.services.email import InMemoryEmailSender

API = "/api/v1/auth"
EMAIL = "client@example.com"
PASSWORD = "Client-Demo-2026"


class FakeClock(Clock):
    def __init__(self) -> None:
        self.current = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)

    def now(self) -> datetime:
        return self.current

    def advance(self, **delta: float) -> None:
        self.current += timedelta(**delta)


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def mailbox() -> InMemoryEmailSender:
    return InMemoryEmailSender()


@pytest.fixture
def client(clock, mailbox):
    # A tiny scrypt cost keeps the suite fast.
    app = create_app(Settings(scrypt_n=2**4), clock=clock, email_sender=mailbox)
    with TestClient(app) as test_client:
        yield test_client


def login(client: TestClient, email: str = EMAIL, password: str = PASSWORD):
    return client.post(f"{API}/login", json={"email": email, "password": password})


def bearer(client: TestClient, email: str = EMAIL, password: str = PASSWORD) -> dict[str, str]:
    response = login(client, email, password)
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def request_code(client: TestClient, mailbox: InMemoryEmailSender, email: str = EMAIL) -> str:
    assert client.post(f"{API}/password-recovery", json={"email": email}).status_code == 202
    return code_in(mailbox)


def code_in(mailbox: InMemoryEmailSender) -> str:
    return re.search(r"código de recuperación es: (\w+)", mailbox.outbox[-1].body).group(1)
