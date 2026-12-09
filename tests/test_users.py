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
    login,
    me,
)


def users_url(organization_id: int, user_id: int | None = None, action: str = "") -> str:
    base = f"/api/v1/organizations/{organization_id}/users"
    return base if user_id is None else f"{base}/{user_id}/{action}"


def test_org_admin_lists_only_their_organization(client):
    response = client.get(users_url(ACME), headers=bearer(client, *ORG_ADMIN))

    assert response.status_code == 200
    assert {user["email"] for user in response.json()} == {ORG_ADMIN[0], AGENT[0], CLIENT[0]}
    assert all("password_hash" not in user for user in response.json())


def test_global_admin_lists_any_organization(client):
    headers = bearer(client, *ADMIN)

    assert len(client.get(users_url(ACME), headers=headers).json()) == 3
    assert len(client.get(users_url(GLOBEX), headers=headers).json()) == 2
    assert client.get(users_url(999), headers=headers).status_code == 404


@pytest.mark.parametrize("account", [AGENT, CLIENT])
def test_agents_and_clients_cannot_manage_users(client, account):
    target = me(client, ORG_ADMIN)["id"]
    headers = bearer(client, *account)

    assert client.get(users_url(ACME), headers=headers).status_code == 403
    url = users_url(ACME, target, "deactivate")
    assert client.post(url, headers=headers).status_code == 403
    url = users_url(ACME, target, "role")
    assert client.patch(url, json={"role": "client"}, headers=headers).status_code == 403


def test_org_admin_cannot_reach_another_organization(client):
    target = me(client, CLIENT)["id"]
    headers = bearer(client, *OTHER_ORG_ADMIN)

    assert client.get(users_url(ACME), headers=headers).status_code == 404
    # Neither through the other organization nor by borrowing the id into their own.
    for organization_id in (ACME, GLOBEX):
        role_url = users_url(organization_id, target, "role")
        assert client.patch(role_url, json={"role": "agent"}, headers=headers).status_code == 404
        for action in ("deactivate", "reactivate"):
            url = users_url(organization_id, target, action)
            assert client.post(url, headers=headers).status_code == 404
    assert login(client, *CLIENT).status_code == 200


@pytest.mark.parametrize("manager", [ORG_ADMIN, ADMIN])
def test_change_role_takes_effect_on_open_sessions(client, manager):
    agent = bearer(client, *AGENT)
    agent_id = me(client, AGENT)["id"]
    assert client.get(users_url(ACME), headers=agent).status_code == 403

    response = client.patch(
        users_url(ACME, agent_id, "role"), json={"role": "org_admin"}, headers=bearer(client, *manager)
    )

    assert response.json()["role"] == "org_admin"
    assert client.get(users_url(ACME), headers=agent).status_code == 200


@pytest.mark.parametrize("role", ["admin", "jefe"])
def test_global_admin_role_cannot_be_assigned(client, role):
    url = users_url(ACME, me(client, AGENT)["id"], "role")

    for manager in (ORG_ADMIN, ADMIN):
        response = client.patch(url, json={"role": role}, headers=bearer(client, *manager))
        assert response.status_code == 422


def test_nobody_can_change_or_deactivate_their_own_account(client):
    own_id = me(client, ORG_ADMIN)["id"]
    headers = bearer(client, *ORG_ADMIN)

    assert client.post(users_url(ACME, own_id, "deactivate"), headers=headers).status_code == 409
    url = users_url(ACME, own_id, "role")
    assert client.patch(url, json={"role": "client"}, headers=headers).status_code == 409


def test_deactivate_and_reactivate(client, mailbox):
    session = bearer(client, *AGENT)
    agent_id = me(client, AGENT)["id"]
    manager = bearer(client, *ORG_ADMIN)

    response = client.post(users_url(ACME, agent_id, "deactivate"), headers=manager)

    assert response.json()["is_active"] is False
    assert login(client, *AGENT).json() == login(client, AGENT[0], "incorrecta").json()
    assert login(client, *AGENT).status_code == 401
    assert client.get(f"{API}/me", headers=session).status_code == 401
    assert client.post(f"{API}/password-recovery", json={"email": AGENT[0]}).status_code == 202
    assert mailbox.outbox == []

    response = client.post(users_url(ACME, agent_id, "reactivate"), headers=manager)

    assert response.json()["is_active"] is True
    assert login(client, *AGENT).status_code == 200
    # Sessions from before the deactivation stay closed.
    assert client.get(f"{API}/me", headers=session).status_code == 401


def test_a_recovery_code_dies_with_the_deactivation(client, mailbox):
    client.post(f"{API}/password-recovery", json={"email": AGENT[0]})
    code = mailbox.outbox[-1].body.split("es: ")[1].split()[0]
    agent_id = me(client, AGENT)["id"]
    manager = bearer(client, *ORG_ADMIN)
    client.post(users_url(ACME, agent_id, "deactivate"), headers=manager)
    client.post(users_url(ACME, agent_id, "reactivate"), headers=manager)

    payload = {"email": AGENT[0], "code": code, "new_password": "Otra-Clave-2026"}
    assert client.post(f"{API}/password-recovery/confirm", json=payload).status_code == 400
