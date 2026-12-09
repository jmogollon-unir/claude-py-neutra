from concurrent.futures import ThreadPoolExecutor

import jwt
import pytest
from conftest import API, EMAIL, PASSWORD, bearer, login

NEW_USER = {"email": "Nueva@Example.com", "full_name": "  Nuria Nueva  ", "password": "una-clave-larga"}


def test_register_creates_a_client_without_exposing_the_password(client):
    response = client.post(f"{API}/register", json=NEW_USER)

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "nueva@example.com"
    assert body["full_name"] == "Nuria Nueva"
    assert body["role"] == "client"
    assert body["organization_id"] is None
    assert set(body) == {"id", "email", "full_name", "role", "organization_id", "is_active", "created_at"}
    assert login(client, "NUEVA@example.com", NEW_USER["password"]).status_code == 200


def test_register_rejects_a_duplicate_email_ignoring_case(client):
    response = client.post(f"{API}/register", json={**NEW_USER, "email": EMAIL.upper()})

    assert response.status_code == 409


@pytest.mark.parametrize(
    "change",
    [{"email": "no-es-un-correo"}, {"full_name": "   "}, {"password": "corta"}, {"role": "admin"}],
)
def test_register_validates_input_and_does_not_echo_it(client, change):
    response = client.post(f"{API}/register", json={**NEW_USER, **change})

    assert response.status_code == 422
    assert all("input" not in item for item in response.json()["detail"])
    assert NEW_USER["password"] not in response.text


def test_login_returns_an_expiring_token(client):
    response = login(client)

    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert response.json()["expires_in"] == 3600
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize(
    ("email", "password"), [(EMAIL, "incorrecta"), ("nadie@example.com", PASSWORD)]
)
def test_login_failures_are_indistinguishable(client, email, password):
    response = login(client, email, password)

    assert response.status_code == 401
    assert response.json() == {"detail": "Correo o contraseña incorrectos."}


def test_me_returns_the_authenticated_user(client):
    response = client.get(f"{API}/me", headers=bearer(client))

    assert response.status_code == 200
    assert response.json()["email"] == EMAIL


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer basura"}, {"Authorization": "Basic YTpi"}])
def test_me_requires_a_valid_token(client, headers):
    response = client.get(f"{API}/me", headers=headers)

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_a_token_signed_with_another_key_is_rejected(client):
    token = bearer(client)["Authorization"].removeprefix("Bearer ")
    claims = jwt.decode(token, options={"verify_signature": False})
    forged = jwt.encode(claims, "x" * 40, algorithm="HS256")

    assert client.get(f"{API}/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_token_expires(client, clock):
    headers = bearer(client)
    clock.advance(minutes=59, seconds=59)
    assert client.get(f"{API}/me", headers=headers).status_code == 200

    clock.advance(seconds=1)
    assert client.get(f"{API}/me", headers=headers).status_code == 401


def test_logout_revokes_only_that_token(client):
    first, second = bearer(client), bearer(client)

    assert client.post(f"{API}/logout", headers=first).status_code == 204

    assert client.get(f"{API}/me", headers=first).status_code == 401
    assert client.post(f"{API}/logout", headers=first).status_code == 401
    assert client.get(f"{API}/me", headers=second).status_code == 200


def test_concurrent_registrations_of_one_email_create_a_single_account(client):
    with ThreadPoolExecutor(max_workers=16) as pool:
        codes = list(pool.map(lambda _: client.post(f"{API}/register", json=NEW_USER).status_code, range(48)))

    assert sorted(codes) == [201] + [409] * 47
