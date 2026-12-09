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
    bearer,
    join,
    me,
)

TICKETS = "/api/v1/tickets"
NEW_TICKET = {"title": "  Pantalla azul  ", "description": "Aparece al arrancar."}


def create(client, account=CLIENT, **fields):
    return client.post(TICKETS, json={**NEW_TICKET, **fields}, headers=bearer(client, *account))


def read(client, ticket_id, account=ADMIN):
    return client.get(f"{TICKETS}/{ticket_id}", headers=bearer(client, *account))


def ids(client, account):
    response = client.get(TICKETS, params={"sort": "id", "dir": "asc"}, headers=bearer(client, *account))
    return [ticket["id"] for ticket in response.json()["items"]]


def test_create_and_read(client, clock):
    author = me(client, CLIENT)

    response = create(client, category=" Hardware ", tags=["Urgente", "pc", "PC"])

    assert response.status_code == 201
    ticket = response.json()
    assert ticket["title"] == "Pantalla azul"
    assert (ticket["status"], ticket["priority"], ticket["category"]) == ("open", "medium", "hardware")
    assert ticket["tags"] == ["pc", "urgente"]
    assert (ticket["organization_id"], ticket["creator_id"]) == (ACME, author["id"])
    assert (ticket["creator_name"], ticket["assignee_id"]) == (author["full_name"], None)
    assert ticket["created_at"] == ticket["updated_at"] == "2026-01-01T12:00:00Z"
    assert read(client, ticket["id"], CLIENT).json() == ticket


@pytest.mark.parametrize(
    "fields",
    [
        {"title": " "},
        {"description": ""},
        {"priority": "critical"},
        {"status": "closed"},
        {"assignee_id": 3},
        {"tags": [str(number) for number in range(11)]},
        {"tags": [""]},
    ],
)
def test_create_validates_input(client, fields):
    assert create(client, **fields).status_code == 422


def test_who_creates_where(client):
    assert create(client, ADMIN).status_code == 422
    assert create(client, ADMIN, organization_id=GLOBEX).json()["organization_id"] == GLOBEX
    assert create(client, ADMIN, organization_id=999).status_code == 404
    assert create(client, AGENT, organization_id=GLOBEX).status_code == 404
    assert create(client, AGENT, organization_id=ACME).status_code == 201


def test_a_deactivated_organization_gets_no_new_tickets(client):
    admin = bearer(client, *ADMIN)
    client.post(f"/api/v1/organizations/{ACME}/deactivate", headers=admin)

    assert create(client, ADMIN, organization_id=ACME).status_code == 409


def test_a_user_without_organization_sees_and_creates_nothing(client):
    account = ("suelta@example.com", "una-clave-larga")
    payload = {"email": account[0], "full_name": "Suelta", "password": account[1]}
    client.post(f"{API}/register", json=payload)
    headers = bearer(client, *account)

    assert client.get(TICKETS, headers=headers).status_code == 403
    assert client.get(f"{TICKETS}/status-counts", headers=headers).status_code == 403
    assert client.get(f"{TICKETS}/1", headers=headers).status_code == 403
    assert client.delete(f"{TICKETS}/1", headers=headers).status_code == 403
    assert create(client, account).status_code == 403


def test_visibility_by_role(client, mailbox):
    other_client = join(client, mailbox, "segundo@example.com", "client")

    assert ids(client, ADMIN) == [1, 2, 3, 4, 5, 6]
    assert ids(client, ORG_ADMIN) == [1, 2, 3, 4]
    assert ids(client, AGENT) == [1, 2, 3, 4]
    assert ids(client, CLIENT) == [1, 2]
    assert ids(client, other_client) == []
    assert ids(client, OTHER_ORG_ADMIN) == [5, 6]


@pytest.mark.parametrize(("account", "ticket_id"), [(CLIENT, 3), (CLIENT, 5), (AGENT, 5), (OTHER_ORG_ADMIN, 1)])
def test_a_hidden_ticket_cannot_be_reached_by_any_operation(client, account, ticket_id):
    before = read(client, ticket_id).json()
    headers = bearer(client, *account)
    url = f"{TICKETS}/{ticket_id}"

    assert client.get(url, headers=headers).status_code == 404
    assert client.patch(url, json={"title": "x"}, headers=headers).status_code == 404
    assert client.put(f"{url}/status", json={"status": "closed"}, headers=headers).status_code == 404
    assert client.put(f"{url}/assignee", json={"assignee_id": None}, headers=headers).status_code == 404
    assert client.delete(url, headers=headers).status_code == 404
    assert read(client, ticket_id).json() == before


def test_filters_never_widen_what_someone_sees(client):
    headers = bearer(client, *AGENT)

    assert client.get(TICKETS, params={"organization_id": GLOBEX}, headers=headers).json()["total"] == 0
    assert client.get(TICKETS, params={"q": "VPN"}, headers=headers).json()["total"] == 0
    assert client.get(f"{TICKETS}/status-counts?organization_id={GLOBEX}", headers=headers).status_code == 404


def test_update_changes_only_what_is_sent(client, clock):
    before = read(client, 1).json()
    headers = bearer(client, *CLIENT)

    response = client.patch(f"{TICKETS}/1", json={"priority": "urgent", "tags": ["acceso", "vip"]}, headers=headers)

    assert response.status_code == 200
    after = response.json()
    assert (after["priority"], after["tags"]) == ("urgent", ["acceso", "vip"])
    assert (after["title"], after["description"]) == (before["title"], before["description"])
    assert after["updated_at"] == "2026-01-01T12:00:00Z" and after["created_at"] == before["created_at"]
    assert client.patch(f"{TICKETS}/1", json={"tags": []}, headers=headers).json()["tags"] == []


@pytest.mark.parametrize(
    "changes", [{"title": None}, {"tags": None}, {"status": "closed"}, {"creator_id": 1}, {"organization_id": 2}]
)
def test_update_rejects_nulls_and_protected_fields(client, changes):
    response = client.patch(f"{TICKETS}/1", json=changes, headers=bearer(client, *ADMIN))

    assert response.status_code == 422


def test_a_client_cannot_edit_a_closed_ticket(client):
    client.put(f"{TICKETS}/1/status", json={"status": "closed"}, headers=bearer(client, *AGENT))

    response = client.patch(f"{TICKETS}/1", json={"title": "x"}, headers=bearer(client, *CLIENT))
    assert response.status_code == 409
    response = client.patch(f"{TICKETS}/1", json={"title": "x"}, headers=bearer(client, *AGENT))
    assert response.status_code == 200


@pytest.mark.parametrize("account", [AGENT, ORG_ADMIN, ADMIN])
def test_staff_change_the_status(client, account):
    response = client.put(f"{TICKETS}/1/status", json={"status": "resolved"}, headers=bearer(client, *account))

    assert response.json()["status"] == "resolved"


def test_clients_cannot_change_status_or_assignee(client):
    headers = bearer(client, *CLIENT)

    assert client.put(f"{TICKETS}/1/status", json={"status": "closed"}, headers=headers).status_code == 403
    assert client.put(f"{TICKETS}/1/assignee", json={"assignee_id": 3}, headers=headers).status_code == 403


def test_assign_and_unassign(client):
    agent = me(client, AGENT)
    headers = bearer(client, *ORG_ADMIN)

    response = client.put(f"{TICKETS}/1/assignee", json={"assignee_id": agent["id"]}, headers=headers)
    assert response.json()["assignee_name"] == agent["full_name"]

    response = client.put(f"{TICKETS}/1/assignee", json={"assignee_id": None}, headers=headers)
    assert response.json()["assignee_id"] is None


@pytest.mark.parametrize("account", [CLIENT, ORG_ADMIN, ADMIN, OTHER_ORG_ADMIN])
def test_only_agents_of_the_organization_can_be_assigned(client, account):
    user_id = me(client, account)["id"]

    response = client.put(f"{TICKETS}/1/assignee", json={"assignee_id": user_id}, headers=bearer(client, *ADMIN))

    assert response.status_code == 422
    assert read(client, 1).json()["assignee_id"] is None


@pytest.mark.parametrize("action", ["deactivate", "role"])
def test_losing_an_agent_releases_their_pending_tickets(client, action):
    agent_id = me(client, AGENT)["id"]
    headers = bearer(client, *ORG_ADMIN)
    client.put(f"{TICKETS}/3/status", json={"status": "resolved"}, headers=headers)
    url = f"/api/v1/organizations/{ACME}/users/{agent_id}/{action}"

    if action == "role":
        assert client.patch(url, json={"role": "client"}, headers=headers).status_code == 200
    else:
        assert client.post(url, headers=headers).status_code == 200

    assert read(client, 2).json()["assignee_id"] is None
    # Finished work keeps saying who did it.
    assert read(client, 3).json()["assignee_id"] == agent_id


@pytest.mark.parametrize(("account", "status"), [(CLIENT, 403), (AGENT, 403), (ORG_ADMIN, 204), (ADMIN, 204)])
def test_delete(client, account, status):
    assert client.delete(f"{TICKETS}/1", headers=bearer(client, *account)).status_code == status

    assert read(client, 1).status_code == (404 if status == 204 else 200)


def test_deleted_ids_are_not_reused(client):
    ticket_id = create(client).json()["id"]
    client.delete(f"{TICKETS}/{ticket_id}", headers=bearer(client, *ADMIN))

    assert create(client).json()["id"] == ticket_id + 1


@pytest.mark.parametrize(
    ("account", "expected"),
    [
        (ADMIN, {"open": 2, "in_progress": 1, "on_hold": 1, "resolved": 1, "closed": 1, "total": 6}),
        (AGENT, {"open": 1, "in_progress": 1, "on_hold": 1, "resolved": 0, "closed": 1, "total": 4}),
        (CLIENT, {"open": 1, "in_progress": 1, "on_hold": 0, "resolved": 0, "closed": 0, "total": 2}),
    ],
)
def test_status_counts(client, account, expected):
    response = client.get(f"{TICKETS}/status-counts", headers=bearer(client, *account))

    assert response.json() == expected


def test_global_admin_counts_one_organization(client):
    response = client.get(f"{TICKETS}/status-counts?organization_id={GLOBEX}", headers=bearer(client, *ADMIN))

    assert (response.json()["open"], response.json()["resolved"], response.json()["total"]) == (1, 1, 2)


def test_tickets_require_a_session(client):
    assert client.get(TICKETS).status_code == 401
    assert client.get(f"{TICKETS}/status-counts").status_code == 401
    assert client.post(TICKETS, json=NEW_TICKET).status_code == 401
