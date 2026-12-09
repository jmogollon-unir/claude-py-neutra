import pytest
from conftest import EMAIL, PASSWORD, code_in


def post(client, path, **fields):
    """Submit a form the way a browser does: load the page first to get the CSRF token."""
    if "ticketflow_csrf" not in client.cookies:
        client.get("/app/login")
    data = {"csrf_token": client.cookies["ticketflow_csrf"], **fields}
    return client.post(path, data=data, follow_redirects=False)


@pytest.mark.parametrize("path", ["/app/register", "/app/login", "/app/recover", "/app/recover/confirm"])
def test_pages_render_with_a_csrf_token(client, path):
    response = client.get(path)

    assert response.status_code == 200
    assert client.cookies["ticketflow_csrf"] in response.text
    assert client.get("/app/static/app.css").status_code == 200


def test_home_requires_a_session(client):
    response = client.get("/app", follow_redirects=False)

    assert (response.status_code, response.headers["location"]) == (303, "/app/login")


def test_register_login_and_logout(client):
    response = post(client, "/app/register", email="web@example.com", full_name="Wendy Web", password=PASSWORD)
    assert response.headers["location"] == "/app/login?registered=1"

    response = post(client, "/app/login", email="web@example.com", password=PASSWORD)
    assert response.headers["location"] == "/app"
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "max-age=3600" in cookie

    assert "Hola, Wendy Web" in client.get("/app").text
    token = client.cookies["ticketflow_session"]

    assert post(client, "/app/logout").headers["location"] == "/app/login"
    assert "ticketflow_session" not in client.cookies
    client.cookies.set("ticketflow_session", token)
    assert client.get("/app", follow_redirects=False).status_code == 303


def test_session_expires_in_the_panel(client, clock):
    post(client, "/app/login", email=EMAIL, password=PASSWORD)
    clock.advance(hours=1)

    assert client.get("/app", follow_redirects=False).headers["location"] == "/app/login"


def test_wrong_password_shows_an_error_and_keeps_the_email(client):
    response = post(client, "/app/login", email=EMAIL, password="incorrecta")

    assert response.status_code == 401
    assert "Correo o contraseña incorrectos." in response.text
    assert f'value="{EMAIL}"' in response.text


def test_register_shows_errors_and_escapes_input(client):
    response = post(client, "/app/register", email="malo", full_name="<script>x</script>", password="corta")

    assert response.status_code == 422
    assert "Introduce un correo válido." in response.text
    assert "<script>x" not in response.text

    response = post(client, "/app/register", email=EMAIL, full_name="Repetido", password=PASSWORD)
    assert response.status_code == 409


def test_recover_password(client, mailbox):
    response = post(client, "/app/recover", email=EMAIL)
    assert response.headers["location"] == "/app/recover/confirm?sent=1"
    code = code_in(mailbox)

    bad = post(client, "/app/recover/confirm", email=EMAIL, code="AAAAAAA0", new_password="Otra-Clave-2026")
    assert bad.status_code == 400

    response = post(client, "/app/recover/confirm", email=EMAIL, code=code, new_password="Otra-Clave-2026")
    assert response.headers["location"] == "/app/login?reset=1"
    assert post(client, "/app/login", email=EMAIL, password="Otra-Clave-2026").status_code == 303


@pytest.mark.parametrize(
    "path", ["/app/register", "/app/login", "/app/logout", "/app/recover", "/app/recover/confirm"]
)
@pytest.mark.parametrize("token", [None, "falso"])
def test_forms_reject_requests_without_a_valid_csrf_token(client, mailbox, path, token):
    client.get("/app/login")
    data = {"email": EMAIL, "password": PASSWORD}
    if token:
        data["csrf_token"] = token

    assert client.post(path, data=data).status_code == 403
    assert mailbox.outbox == []
