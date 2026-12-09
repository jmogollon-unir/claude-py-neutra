"""Journeys that cross modules, and the seams between them."""

import csv
import io

import pytest
from conftest import ADMIN, AGENT, API, audit, bearer, code_in, login, notifications, token_in
from test_web_auth import post
from test_web_users import sign_in

TICKETS = "/api/v1/tickets"
PASSWORD = "una-clave-larga"


def accept(client, token, name):
    payload = {"token": token, "full_name": name, "password": PASSWORD}
    assert client.post("/api/v1/invitations/accept", json=payload).status_code == 200


def test_from_a_new_organization_to_its_monthly_report(client, mailbox):
    admin = bearer(client, *ADMIN)
    organization = client.post("/api/v1/organizations", json={"name": "Initech"}, headers=admin).json()
    invitations = f"/api/v1/organizations/{organization['id']}/invitations"

    client.post(invitations, json={"email": "jefa@example.com", "role": "org_admin"}, headers=admin)
    accept(client, token_in(mailbox), "Julia Jefa")
    manager = ("jefa@example.com", PASSWORD)
    for email, role in [("tecnico@example.com", "agent"), ("usuaria@example.com", "client")]:
        client.post(invitations, json={"email": email, "role": role}, headers=bearer(client, *manager))
        accept(client, token_in(mailbox), email.split("@")[0])
    agent, customer = ("tecnico@example.com", PASSWORD), ("usuaria@example.com", PASSWORD)

    payload = {"title": "No arranca", "description": "El portátil no enciende.", "priority": "high"}
    ticket = client.post(TICKETS, json=payload, headers=bearer(client, *customer)).json()
    url = f"{TICKETS}/{ticket['id']}"
    agent_id = client.get(f"{API}/me", headers=bearer(client, *agent)).json()["id"]
    client.put(f"{url}/assignee", json={"assignee_id": agent_id}, headers=bearer(client, *manager))
    client.put(f"{url}/status", json={"status": "closed"}, headers=bearer(client, *agent))

    assert [item["type"] for item in notifications(client, agent)] == ["ticket_assigned", "invitation"]
    assert [item["type"] for item in notifications(client, customer)] == ["ticket_status_changed", "invitation"]

    export = client.get("/api/v1/exports/tickets?format=csv", headers=bearer(client, *customer))
    [row] = csv.DictReader(io.StringIO(export.content.decode("utf-8-sig")))
    assert (row["Estado"], row["Agente"]) == ("Cerrado", "tecnico")

    report = client.get("/api/v1/reports/monthly?month=2026-01", headers=bearer(client, *manager)).json()
    assert [(item["agent_name"], item["opened"], item["closed"]) for item in report["rows"]] == [("tecnico", 1, 1)]

    actions = [entry["action"] for entry in audit(client, manager, entity_type="ticket")]
    assert actions == ["ticket.created", "ticket.updated", "ticket.updated"]


def test_a_recovered_password_works_in_the_panel(client, mailbox):
    client.post(f"{API}/password-recovery", json={"email": AGENT[0]})
    payload = {"email": AGENT[0], "code": code_in(mailbox), "new_password": PASSWORD}
    assert client.post(f"{API}/password-recovery/confirm", json=payload).status_code == 204

    sign_in(client, (AGENT[0], PASSWORD))

    assert client.get("/app/tickets").status_code == 200


def create(client, **fields):
    payload = {"title": "Título", "description": "línea 1\nlínea 2", **fields}
    return client.post(TICKETS, json=payload, headers=bearer(client, *AGENT)).json()


def save_untouched(client, ticket):
    """What a browser sends when "save" is pressed on the edit page without changing anything."""
    return post(
        client,
        f"/app/tickets/{ticket['id']}/edit",
        title=ticket["title"].replace("\r", "").replace("\n", ""),
        description=ticket["description"].replace("\n", "\r\n"),
        priority=ticket["priority"],
        category=ticket["category"],
        tags=", ".join(ticket["tags"]),
        status=ticket["status"],
        assignee_id=ticket["assignee_id"] or "",
    )


@pytest.mark.parametrize(
    "fields", [{}, {"tags": ["a, b", "c"]}, {"title": "dos\nlíneas"}], ids=["multiline", "comma-tag", "title"]
)
def test_saving_an_untouched_ticket_in_the_panel_changes_nothing(client, clock, fields):
    ticket = create(client, **fields)
    sign_in(client, AGENT)
    clock.advance(minutes=1)

    assert save_untouched(client, ticket).status_code == 303

    assert client.get(f"{TICKETS}/{ticket['id']}", headers=bearer(client, *AGENT)).json() == ticket
    assert audit(client, action="ticket.updated") == []


def test_changing_only_the_priority_keeps_a_tag_with_a_comma(client):
    ticket = create(client, tags=["a, b"])
    sign_in(client, AGENT)

    assert save_untouched(client, {**ticket, "priority": "urgent"}).status_code == 303

    [entry] = audit(client, action="ticket.updated")
    assert entry["data"]["changes"] == {"priority": {"from": "medium", "to": "urgent"}}


def test_line_breaks_count_once_towards_the_description_limit(client):
    sign_in(client, AGENT)
    description = ("a" * 99 + "\r\n") * 99 + "a" * 100  # 10 000 characters as the textarea counts them

    response = post(
        client,
        "/app/tickets/new",
        title="Largo",
        description=description,
        priority="low",
        category="general",
        tags="",
    )

    assert response.status_code == 303


def test_an_unexpected_error_does_not_block_later_requests(client, monkeypatch):
    def fail(*_args):
        raise RuntimeError("boom")

    with monkeypatch.context() as patch:
        patch.setattr("ticketflow.services.tickets.TicketService.search", fail)
        headers = bearer(client, *AGENT)
        for _ in range(3):
            assert client.get(TICKETS, headers=headers).status_code == 500

    assert client.get(TICKETS, headers=headers).status_code == 200
    assert login(client, *AGENT).status_code == 200


def test_the_api_documentation_can_be_generated(client):
    response = client.get("/openapi.json")

    assert response.status_code == 200
    operations = [op["operationId"] for path in response.json()["paths"].values() for op in path.values()]
    assert len(operations) == len(set(operations))
    assert client.get("/docs").status_code == 200
