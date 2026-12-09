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
    invite,
    login,
    me,
    token_in,
)

GUEST = "invitada@example.com"
PASSWORD = "una-clave-larga"


def accept(client, token, full_name="Irene Invitada", password=PASSWORD):
    payload = {"token": token, "full_name": full_name, "password": password}
    return client.post("/api/v1/invitations/accept", json=payload)


@pytest.mark.parametrize("role", ["org_admin", "agent", "client"])
def test_invite_and_accept(client, mailbox, role):
    response = invite(client, GUEST.upper(), role)

    assert response.status_code == 201
    assert response.json()["email"] == GUEST
    message = mailbox.outbox[-1]
    assert message.to == GUEST
    assert "http://127.0.0.1:8000/app/invitations/accept?token=" in message.body
    assert token_in(mailbox) not in response.text

    user = accept(client, token_in(mailbox)).json()

    assert (user["email"], user["role"], user["organization_id"]) == (GUEST, role, ACME)
    assert login(client, GUEST, PASSWORD).status_code == 200


def test_global_admin_sets_up_a_new_organization(client, mailbox):
    headers = bearer(client, *ADMIN)
    organization = client.post("/api/v1/organizations", json={"name": "Initech"}, headers=headers).json()

    assert invite(client, GUEST, "org_admin", organization["id"], by=ADMIN).status_code == 201
    assert accept(client, token_in(mailbox)).status_code == 200

    members = client.get(
        f"/api/v1/organizations/{organization['id']}/users", headers=bearer(client, GUEST, PASSWORD)
    ).json()
    assert [member["email"] for member in members] == [GUEST]


def test_the_link_works_only_once(client, mailbox):
    invite(client, GUEST)
    token = token_in(mailbox)
    assert accept(client, token).status_code == 200

    assert accept(client, token, password="otra-clave-larga").status_code == 400
    assert login(client, GUEST, PASSWORD).status_code == 200


def test_the_link_expires(client, mailbox, clock):
    invite(client, GUEST)
    clock.advance(hours=72)

    assert accept(client, token_in(mailbox)).status_code == 400


def test_invalid_data_does_not_consume_the_link(client, mailbox):
    invite(client, GUEST)

    assert accept(client, token_in(mailbox), password="corta").status_code == 422
    assert accept(client, "inventado").status_code == 400
    assert accept(client, token_in(mailbox)).status_code == 200


def test_inviting_again_replaces_the_previous_link(client, mailbox):
    invite(client, GUEST)
    first = token_in(mailbox)
    invite(client, GUEST, "client")

    assert accept(client, first).status_code == 400
    assert accept(client, token_in(mailbox)).json()["role"] == "client"


def test_the_first_organization_to_be_accepted_wins(client, mailbox):
    invite(client, GUEST)
    acme = token_in(mailbox)
    invite(client, GUEST, organization_id=GLOBEX, by=OTHER_ORG_ADMIN)
    globex = token_in(mailbox)

    assert accept(client, globex).json()["organization_id"] == GLOBEX
    assert accept(client, acme).status_code == 400


def test_a_self_registered_account_joins_and_its_old_password_stops_working(client, mailbox):
    # Anyone can register an address they do not own; the invitation goes to its owner.
    old = "clave-de-quien-registro"
    client.post(f"{API}/register", json={"email": GUEST, "full_name": "Alguien", "password": old})
    old_session = bearer(client, GUEST, old)
    old_id = client.get(f"{API}/me", headers=old_session).json()["id"]

    assert invite(client, GUEST).status_code == 201
    user = accept(client, token_in(mailbox)).json()

    assert (user["id"], user["organization_id"], user["role"]) == (old_id, ACME, "agent")
    assert user["full_name"] == "Irene Invitada"
    assert login(client, GUEST, old).status_code == 401
    assert client.get(f"{API}/me", headers=old_session).status_code == 401


@pytest.mark.parametrize("email", [AGENT[0], "client@example.org", ADMIN[0]])
def test_accounts_already_placed_cannot_be_invited(client, mailbox, email):
    assert invite(client, email).status_code == 409
    assert mailbox.outbox == []


@pytest.mark.parametrize("account", [AGENT, CLIENT])
def test_agents_and_clients_cannot_invite(client, mailbox, account):
    assert invite(client, GUEST, by=account).status_code == 403
    assert mailbox.outbox == []


def test_org_admin_cannot_invite_into_another_organization(client, mailbox):
    assert invite(client, GUEST, organization_id=GLOBEX).status_code == 404
    assert mailbox.outbox == []


def test_global_admin_role_cannot_be_invited(client, mailbox):
    assert invite(client, GUEST, "admin", by=ADMIN).status_code == 422
    assert mailbox.outbox == []


def test_members_of_one_organization_stay_out_of_the_other(client, mailbox):
    invite(client, GUEST, "org_admin")
    accept(client, token_in(mailbox))
    headers = bearer(client, GUEST, PASSWORD)

    assert client.get(f"/api/v1/organizations/{GLOBEX}/users", headers=headers).status_code == 404
    assert me(client, ORG_ADMIN)["organization_id"] == ACME
