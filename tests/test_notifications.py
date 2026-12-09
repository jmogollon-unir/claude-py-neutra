import pytest
from conftest import (
    ADMIN,
    AGENT,
    API,
    CLIENT,
    ORG_ADMIN,
    FakeClock,
    bearer,
    invite,
    join,
    me,
    notifications,
    token_in,
)
from fastapi.testclient import TestClient

from ticketflow.config import Settings
from ticketflow.main import create_app


def assign(client, ticket_id, agent=AGENT, by=ORG_ADMIN):
    payload = {"assignee_id": me(client, agent)["id"]}
    return client.put(f"/api/v1/tickets/{ticket_id}/assignee", json=payload, headers=bearer(client, *by))


def set_status(client, ticket_id, status, by=ORG_ADMIN):
    url = f"/api/v1/tickets/{ticket_id}/status"
    return client.put(url, json={"status": status}, headers=bearer(client, *by))


def recipients(mailbox):
    return sorted(message.to for message in mailbox.outbox)


def test_assignment_notifies_the_agent(client, mailbox):
    assert assign(client, 1).status_code == 200

    assert recipients(mailbox) == [AGENT[0]]
    [notification] = notifications(client, AGENT)
    assert (notification["type"], notification["ticket_id"]) == ("ticket_assigned", 1)
    assert notification["subject"] == mailbox.outbox[0].subject
    assert "No puedo iniciar sesión" in notification["message"]

    # Assigning the same person again is not news.
    assign(client, 1)
    assert len(mailbox.outbox) == 1


def test_status_changes_notify_creator_and_assignee(client, mailbox):
    # Ticket 2 was created by the client and is assigned to the agent.
    set_status(client, 2, "resolved")

    assert recipients(mailbox) == [AGENT[0], CLIENT[0]]
    [notification] = notifications(client, CLIENT)
    assert notification["type"] == "ticket_status_changed"
    assert "«En progreso» a «Resuelto»" in notification["message"]

    set_status(client, 2, "resolved")
    assert len(mailbox.outbox) == 2


def test_nobody_is_notified_of_their_own_actions(client, mailbox):
    set_status(client, 2, "on_hold", by=AGENT)
    assert recipients(mailbox) == [CLIENT[0]]

    mailbox.outbox.clear()
    assign(client, 1, by=AGENT)
    assert mailbox.outbox == []


def test_other_changes_and_unassigning_send_nothing(client, mailbox):
    headers = bearer(client, *ORG_ADMIN)
    client.patch("/api/v1/tickets/2", json={"priority": "urgent"}, headers=headers)
    client.put("/api/v1/tickets/2/assignee", json={"assignee_id": None}, headers=headers)

    assert mailbox.outbox == []


def test_disabled_accounts_receive_nothing(client, mailbox):
    client_id = me(client, CLIENT)["id"]
    url = f"/api/v1/organizations/1/users/{client_id}/deactivate"
    client.post(url, headers=bearer(client, *ORG_ADMIN))

    set_status(client, 2, "resolved")

    assert recipients(mailbox) == [AGENT[0]]


def test_rejected_changes_notify_nobody(client, mailbox):
    assert set_status(client, 2, "closed", by=CLIENT).status_code == 403
    assert mailbox.outbox == []


def test_an_invitation_shows_up_once_the_account_exists(client, mailbox):
    invite(client, "nueva@example.com")
    token = token_in(mailbox)
    payload = {"token": token, "full_name": "Nueva", "password": "una-clave-larga"}
    client.post("/api/v1/invitations/accept", json=payload)

    [notification] = notifications(client, ("nueva@example.com", "una-clave-larga"))

    assert notification["type"] == "invitation"
    assert "Acme Soporte" in notification["message"]
    assert token not in notification["message"] + notification["subject"]


def test_an_existing_account_sees_the_invitation_before_accepting_it(client, mailbox):
    account = ("suelta@example.com", "una-clave-larga")
    payload = {"email": account[0], "full_name": "Suelta", "password": account[1]}
    client.post(f"{API}/register", json=payload)

    invite(client, account[0])

    [notification] = notifications(client, account)
    assert token_in(mailbox) not in str(notification)


def test_each_user_lists_only_their_own(client, mailbox):
    other = join(client, mailbox, "segundo@example.com", "client")
    set_status(client, 2, "resolved")

    assert notifications(client, ADMIN) == []
    assert [item["type"] for item in notifications(client, other)] == ["invitation"]
    assert [item["ticket_id"] for item in notifications(client, CLIENT)] == [2]


def test_newest_first_and_paginated(client):
    set_status(client, 1, "in_progress")
    set_status(client, 2, "resolved")
    headers = bearer(client, *CLIENT)

    page = client.get("/api/v1/notifications?page_size=1", headers=headers).json()

    assert (page["total"], page["pages"], page["items"][0]["ticket_id"]) == (2, 2, 2)
    assert client.get("/api/v1/notifications").status_code == 401


class BrokenMailer:
    def send(self, message):
        raise ConnectionError("servidor de correo caído")


def test_a_failed_email_does_not_undo_the_change():
    app = create_app(Settings(scrypt_n=2**4), clock=FakeClock(), email_sender=BrokenMailer())
    with TestClient(app) as client:
        response = set_status(client, 2, "resolved")

        assert (response.status_code, response.json()["status"]) == (200, "resolved")
        assert len(notifications(client, CLIENT)) == 1


@pytest.mark.parametrize("title", ["Fallo\r\nBcc: otro@example.com", "x" * 200])
def test_subjects_are_safe_headers(client, mailbox, title):
    headers = bearer(client, *CLIENT)
    ticket = client.post("/api/v1/tickets", json={"title": title, "description": "d"}, headers=headers).json()

    set_status(client, ticket["id"], "closed")

    assert "\n" not in mailbox.outbox[-1].subject and "\r" not in mailbox.outbox[-1].subject
    assert len(notifications(client, CLIENT)[0]["message"]) <= 600
