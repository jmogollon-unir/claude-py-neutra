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
ADMIN = ("admin@example.com", "Admin-Demo-2026")
ORG_ADMIN = ("orgadmin@example.com", "OrgAdmin-Demo-2026")
AGENT = ("agent@example.com", "Agent-Demo-2026")
CLIENT = (EMAIL, PASSWORD)
OTHER_ORG_ADMIN = ("orgadmin@example.org", "OrgAdmin-Demo-2026")
# Ids given by the fixtures.
ACME, GLOBEX = 1, 2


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


def me(client: TestClient, account: tuple[str, str]) -> dict:
    return client.get(f"{API}/me", headers=bearer(client, *account)).json()


def invite(client: TestClient, email: str, role: str = "agent", organization_id: int = ACME, by=ORG_ADMIN):
    return client.post(
        f"/api/v1/organizations/{organization_id}/invitations",
        json={"email": email, "role": role},
        headers=bearer(client, *by),
    )


def token_in(mailbox: InMemoryEmailSender) -> str:
    return re.search(r"/app/invitations/accept\?token=([\w-]+)", mailbox.outbox[-1].body).group(1)


def join(client: TestClient, mailbox: InMemoryEmailSender, email: str, role: str, organization_id: int = ACME):
    """Add a member through an invitation and return their credentials."""
    assert invite(client, email, role, organization_id, by=ADMIN).status_code == 201
    payload = {"token": token_in(mailbox), "full_name": email.split("@")[0], "password": "una-clave-larga"}
    assert client.post("/api/v1/invitations/accept", json=payload).status_code == 200
    return email, "una-clave-larga"


def audit(client: TestClient, account=ADMIN, **params) -> list[dict]:
    """Audit entries, oldest first."""
    response = client.get("/api/v1/audit", params={"page_size": 100, **params}, headers=bearer(client, *account))
    assert response.status_code == 200, response.text
    return response.json()["items"][::-1]


def notifications(client: TestClient, account) -> list[dict]:
    response = client.get("/api/v1/notifications", headers=bearer(client, *account))
    assert response.status_code == 200, response.text
    return response.json()["items"]
