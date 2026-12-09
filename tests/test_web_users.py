from conftest import ACME, ADMIN, AGENT, CLIENT, GLOBEX, ORG_ADMIN, token_in
from test_web_auth import post

GUEST = "invitada@example.com"


def sign_in(client, account):
    assert post(client, "/app/login", email=account[0], password=account[1]).status_code == 303


def test_user_pages_require_a_session(client):
    response = client.get("/app/users", follow_redirects=False)

    assert (response.status_code, response.headers["location"]) == (303, "/app/login")
    response = post(client, "/app/users/invite", organization_id=ACME, email=GUEST, role="agent")
    assert response.headers["location"] == "/app/login"


def test_org_admin_sees_their_users_and_the_invitation_form(client):
    sign_in(client, ORG_ADMIN)
    assert 'href="/app/users"' in client.get("/app").text

    page = client.get("/app/users")

    assert page.status_code == 200
    assert "Usuarios de Acme Soporte" in page.text
    assert AGENT[0] in page.text and "client@example.org" not in page.text
    assert 'action="/app/users/invite"' in page.text
    assert 'value="admin"' not in page.text


def test_global_admin_chooses_an_organization(client):
    sign_in(client, ADMIN)

    assert "Globex" in client.get("/app/users").text
    assert "client@example.org" in client.get(f"/app/users?organization_id={GLOBEX}").text


def test_the_panel_enforces_permissions(client, mailbox):
    sign_in(client, CLIENT)
    assert 'href="/app/users"' not in client.get("/app").text
    response = client.get("/app/users")
    assert response.status_code == 403
    assert "No tienes permiso" in response.text
    assert post(client, "/app/users/invite", organization_id=ACME, email=GUEST, role="agent").status_code == 403

    sign_in(client, ORG_ADMIN)
    assert client.get(f"/app/users?organization_id={GLOBEX}").status_code == 404
    assert post(client, "/app/users/invite", organization_id=GLOBEX, email=GUEST, role="agent").status_code == 404
    assert mailbox.outbox == []


def test_invite_from_the_panel_and_accept_the_link(client, mailbox):
    sign_in(client, ORG_ADMIN)
    response = post(client, "/app/users/invite", organization_id=ACME, email=GUEST, role="agent")
    assert response.headers["location"] == f"/app/users?organization_id={ACME}&invited=1"
    assert "Invitación enviada." in client.get(response.headers["location"]).text
    token = token_in(mailbox)
    client.cookies.clear()

    page = client.get(f"/app/invitations/accept?token={token}")
    assert "Acme Soporte" in page.text and GUEST in page.text
    assert page.headers["referrer-policy"] == "no-referrer"

    short = post(client, "/app/invitations/accept", token=token, full_name="Irene", password="corta")
    assert short.status_code == 422
    response = post(client, "/app/invitations/accept", token=token, full_name="Irene", password="una-clave-larga")
    assert response.headers["location"] == "/app/login?activated=1"
    assert client.get(f"/app/invitations/accept?token={token}").status_code == 400
    sign_in(client, (GUEST, "una-clave-larga"))


def test_invitation_form_shows_errors(client):
    sign_in(client, ORG_ADMIN)

    response = post(client, "/app/users/invite", organization_id=ACME, email="malo", role="admin")
    assert response.status_code == 422
    assert "Introduce un correo válido." in response.text and "Elige un rol válido." in response.text

    response = post(client, "/app/users/invite", organization_id=ACME, email=AGENT[0], role="agent")
    assert response.status_code == 409


def test_invitation_forms_require_csrf(client, mailbox):
    sign_in(client, ORG_ADMIN)

    data = {"organization_id": ACME, "email": GUEST, "role": "agent"}
    assert client.post("/app/users/invite", data=data).status_code == 403
    assert client.post("/app/invitations/accept", data={"token": "x"}).status_code == 403
    assert mailbox.outbox == []
