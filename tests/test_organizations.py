import pytest
from conftest import (
    ACME,
    ADMIN,
    AGENT,
    CLIENT,
    ORG_ADMIN,
    OTHER_ORG_ADMIN,
    bearer,
    invite,
    login,
    token_in,
)

ORGANIZATIONS = "/api/v1/organizations"


def test_global_admin_creates_lists_and_reads_organizations(client):
    headers = bearer(client, *ADMIN)

    response = client.post(ORGANIZATIONS, json={"name": "  Initech "}, headers=headers)

    assert response.status_code == 201
    created = response.json()
    assert (created["name"], created["is_active"]) == ("Initech", True)
    assert client.get(f"{ORGANIZATIONS}/{created['id']}", headers=headers).json() == created
    names = [item["name"] for item in client.get(ORGANIZATIONS, headers=headers).json()]
    assert names == ["Acme Soporte", "Globex", "Initech"]


def test_organization_names_are_unique_ignoring_case(client):
    headers = bearer(client, *ADMIN)
    assert client.post(ORGANIZATIONS, json={"name": "Ñandú"}, headers=headers).status_code == 201

    assert client.post(ORGANIZATIONS, json={"name": "ÑANDÚ"}, headers=headers).status_code == 409
    assert client.post(ORGANIZATIONS, json={"name": "   "}, headers=headers).status_code == 422


@pytest.mark.parametrize("account", [ORG_ADMIN, AGENT, CLIENT])
def test_only_the_global_admin_manages_organizations(client, account):
    headers = bearer(client, *account)

    assert client.get(ORGANIZATIONS, headers=headers).status_code == 403
    assert client.get(f"{ORGANIZATIONS}/{ACME}", headers=headers).status_code == 403
    assert client.post(ORGANIZATIONS, json={"name": "Nueva"}, headers=headers).status_code == 403
    assert client.post(f"{ORGANIZATIONS}/{ACME}/deactivate", headers=headers).status_code == 403


def test_organization_endpoints_require_a_session(client):
    assert client.get(ORGANIZATIONS).status_code == 401
    assert client.post(f"{ORGANIZATIONS}/{ACME}/deactivate").status_code == 401


def test_unknown_or_oversized_ids(client):
    headers = bearer(client, *ADMIN)

    assert client.get(f"{ORGANIZATIONS}/999", headers=headers).status_code == 404
    assert client.get(f"{ORGANIZATIONS}/{2**63}", headers=headers).status_code == 422


def test_deactivating_an_organization_locks_its_members_out(client, mailbox):
    member = bearer(client, *ORG_ADMIN)
    assert invite(client, "pendiente@example.com").status_code == 201
    invitation = token_in(mailbox)
    admin = bearer(client, *ADMIN)

    response = client.post(f"{ORGANIZATIONS}/{ACME}/deactivate", headers=admin)

    assert response.json()["is_active"] is False
    assert client.get("/api/v1/auth/me", headers=member).status_code == 401
    assert login(client, *ORG_ADMIN).status_code == 401
    assert login(client, *CLIENT).status_code == 401
    assert login(client, *OTHER_ORG_ADMIN).status_code == 200
    accept = {"token": invitation, "full_name": "Tarde", "password": "una-clave-larga"}
    assert client.post("/api/v1/invitations/accept", json=accept).status_code == 400
    assert invite(client, "otra@example.com", by=ADMIN).status_code == 409
