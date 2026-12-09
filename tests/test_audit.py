import json

import pytest
from conftest import (
    ACME,
    ADMIN,
    AGENT,
    API,
    CLIENT,
    GLOBEX,
    ORG_ADMIN,
    OTHER_ORG_ADMIN,
    audit,
    bearer,
    code_in,
    invite,
    login,
    me,
    token_in,
)

NEW_TICKET = {"title": "Pantalla azul", "description": "Aparece al arrancar."}


def last(client, action, **params):
    """The most recent entry of an action."""
    entries = audit(client, action=action, **params)
    assert entries, f"no entry for {action}"
    return entries[-1]


def test_login_and_logout(client):
    user_id = me(client, AGENT)["id"]
    headers = bearer(client, *AGENT)
    client.post(f"{API}/logout", headers=headers)

    entry = last(client, "auth.logout")

    assert (entry["actor_id"], entry["actor_email"], entry["organization_id"]) == (user_id, AGENT[0], ACME)
    assert (entry["entity_type"], entry["entity_id"]) == ("user", user_id)
    assert entry["occurred_at"] == "2026-01-01T12:00:00Z"
    assert last(client, "auth.login", actor=AGENT[0].upper())["actor_id"] == user_id


def test_failed_logins_are_recorded_without_the_password(client):
    login(client, AGENT[0], "contraseña-probada")
    login(client, "nadie@example.com", "contraseña-probada")

    known, unknown = audit(client, action="auth.login_failed")

    assert (known["actor_id"], known["actor_email"], known["organization_id"]) == (None, AGENT[0], ACME)
    assert (unknown["actor_email"], unknown["entity_id"], unknown["organization_id"]) == (
        "nadie@example.com",
        None,
        None,
    )
    assert "contraseña-probada" not in json.dumps(audit(client), ensure_ascii=False)


def test_ticket_changes_keep_the_old_and_new_values(client):
    headers = bearer(client, *AGENT)
    agent_id = me(client, AGENT)["id"]
    client.patch("/api/v1/tickets/1", json={"priority": "urgent", "tags": ["vip"]}, headers=headers)
    client.put("/api/v1/tickets/1/status", json={"status": "in_progress"}, headers=headers)
    client.put("/api/v1/tickets/1/assignee", json={"assignee_id": agent_id}, headers=headers)

    changes = [entry["data"]["changes"] for entry in audit(client, entity_type="ticket", entity_id=1)]

    assert changes == [
        {
            "priority": {"from": "high", "to": "urgent"},
            "tags": {"from": ["acceso", "contraseña"], "to": ["vip"]},
        },
        {"status": {"from": "open", "to": "in_progress"}},
        {"assignee_id": {"from": None, "to": agent_id}},
    ]


def test_saving_without_changes_records_nothing(client, clock):
    headers = bearer(client, *AGENT)
    before = client.get("/api/v1/tickets/1", headers=headers).json()

    response = client.patch(
        "/api/v1/tickets/1", json={"title": before["title"], "tags": ["contraseña", "acceso"]}, headers=headers
    )

    assert response.json()["updated_at"] == before["updated_at"]
    assert audit(client, entity_type="ticket") == []


def test_creation_and_deletion_keep_what_the_ticket_said(client):
    ticket = client.post("/api/v1/tickets", json=NEW_TICKET, headers=bearer(client, *CLIENT)).json()
    client.delete(f"/api/v1/tickets/{ticket['id']}", headers=bearer(client, *ORG_ADMIN))

    created, deleted = audit(client, entity_type="ticket", entity_id=ticket["id"])

    assert (created["action"], created["actor_email"]) == ("ticket.created", CLIENT[0])
    assert (deleted["action"], deleted["actor_email"]) == ("ticket.deleted", ORG_ADMIN[0])
    assert deleted["data"]["title"] == NEW_TICKET["title"]


def test_user_management(client):
    agent_id = me(client, AGENT)["id"]
    headers = bearer(client, *ORG_ADMIN)
    base = f"/api/v1/organizations/{ACME}/users/{agent_id}"
    client.put("/api/v1/tickets/1/assignee", json={"assignee_id": agent_id}, headers=headers)

    client.patch(f"{base}/role", json={"role": "client"}, headers=headers)
    client.patch(f"{base}/role", json={"role": "client"}, headers=headers)
    client.post(f"{base}/deactivate", headers=headers)
    client.post(f"{base}/deactivate", headers=headers)
    client.post(f"{base}/reactivate", headers=headers)

    entries = audit(client, entity_type="user", entity_id=agent_id, actor=ORG_ADMIN[0])
    assert [entry["action"] for entry in entries] == ["user.role_changed", "user.deactivated", "user.reactivated"]
    assert entries[0]["data"] == {"email": AGENT[0], "from": "agent", "to": "client"}
    # Releasing the agent's tickets is a ticket change too.
    released = audit(client, action="ticket.updated")[-3:]
    assert {entry["entity_id"] for entry in released} == {1, 2, 3}
    assert all(entry["data"]["changes"]["assignee_id"] == {"from": agent_id, "to": None} for entry in released)


def test_organizations(client):
    headers = bearer(client, *ADMIN)
    created = client.post("/api/v1/organizations", json={"name": "Initech"}, headers=headers).json()
    client.post(f"/api/v1/organizations/{created['id']}/deactivate", headers=headers)
    client.post(f"/api/v1/organizations/{created['id']}/deactivate", headers=headers)

    entries = audit(client, entity_type="organization", entity_id=created["id"])

    assert [entry["action"] for entry in entries] == ["organization.created", "organization.deactivated"]


def test_invitations_and_account_recovery_never_store_secrets(client, mailbox):
    invite(client, "nueva@example.com")
    token = token_in(mailbox)
    payload = {"token": token, "full_name": "Nueva", "password": "clave-de-la-nueva"}
    client.post("/api/v1/invitations/accept", json=payload)
    client.post(f"{API}/password-recovery", json={"email": CLIENT[0]})
    code = code_in(mailbox)
    reset = {"email": CLIENT[0], "code": code, "new_password": "clave-restablecida"}
    client.post(f"{API}/password-recovery/confirm", json=reset)

    assert last(client, "user.invited")["data"] == {"email": "nueva@example.com", "role": "agent"}
    assert last(client, "user.invitation_accepted")["actor_email"] == "nueva@example.com"
    assert last(client, "auth.password_reset_requested")["actor_email"] == CLIENT[0]
    assert last(client, "auth.password_reset")["actor_email"] == CLIENT[0]
    recorded = json.dumps(audit(client), ensure_ascii=False)
    for secret in (token, code, "clave-de-la-nueva", "clave-restablecida", "scrypt$"):
        assert secret not in recorded


def test_exports(client):
    headers = bearer(client, *AGENT)
    client.get("/api/v1/exports/tickets?format=zip&status=open&filename=x", headers=headers)
    client.get("/api/v1/reports/monthly/export?format=pdf&month=2025-11", headers=headers)

    tickets, report = last(client, "export.tickets"), last(client, "export.monthly_report")

    assert tickets["data"] == {"file": "x.zip", "filters": {"status": "open"}, "count": 1}
    assert (tickets["actor_email"], tickets["organization_id"]) == (AGENT[0], ACME)
    assert report["data"] == {
        "file": "informe-mensual-2025-11.pdf",
        "month": "2025-11",
        "organization_id": None,
    }


def test_rejected_actions_are_not_recorded(client):
    headers = bearer(client, *CLIENT)
    client.delete("/api/v1/tickets/1", headers=headers)
    client.put("/api/v1/tickets/1/status", json={"status": "closed"}, headers=headers)
    client.get("/api/v1/exports/tickets?format=csv&filename=../x", headers=headers)

    assert {entry["action"] for entry in audit(client)} == {"auth.login"}


@pytest.mark.parametrize("account", [AGENT, CLIENT])
def test_only_administrators_read_the_audit_trail(client, account):
    assert client.get("/api/v1/audit", headers=bearer(client, *account)).status_code == 403


def test_the_audit_trail_requires_a_session(client):
    assert client.get("/api/v1/audit").status_code == 401


def test_an_organization_admin_only_sees_their_organization(client):
    for account in (ADMIN, ORG_ADMIN, OTHER_ORG_ADMIN):
        bearer(client, *account)

    own = audit(client, ORG_ADMIN)

    assert own and {entry["organization_id"] for entry in own} == {ACME}
    assert ADMIN[0] not in {entry["actor_email"] for entry in own}
    assert audit(client, ORG_ADMIN, actor=OTHER_ORG_ADMIN[0]) == []
    headers = bearer(client, *ORG_ADMIN)
    assert client.get(f"/api/v1/audit?organization_id={GLOBEX}", headers=headers).status_code == 404
    assert {entry["organization_id"] for entry in audit(client, organization_id=GLOBEX)} == {GLOBEX}


def test_newest_first_with_pagination_and_dates(client, clock):
    bearer(client, *AGENT)
    clock.advance(days=2)
    headers = bearer(client, *ADMIN)

    page = client.get("/api/v1/audit?page_size=1", headers=headers).json()

    assert (page["total"], page["pages"], page["items"][0]["actor_email"]) == (2, 2, ADMIN[0])
    # Each query signs in again, so only the agent's entry is stable across them.
    assert [entry["actor_email"] for entry in audit(client, date_to="2026-01-01")] == [AGENT[0]]
    assert AGENT[0] not in {entry["actor_email"] for entry in audit(client, date_from="2026-01-02")}


@pytest.mark.parametrize(
    "query", ["action=borrar", "date_from=2026-02-01&date_to=2026-01-01", "page_size=0", "orden=asc"]
)
def test_invalid_audit_filters(client, query):
    assert client.get(f"/api/v1/audit?{query}", headers=bearer(client, *ADMIN)).status_code == 422
