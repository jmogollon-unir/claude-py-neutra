import json

import pytest
from conftest import bearer
from fastapi.testclient import TestClient
from pydantic import ValidationError

from ticketflow.config import Settings
from ticketflow.main import create_app


@pytest.mark.parametrize(
    ("email", "password", "role"),
    [
        ("admin@example.com", "Admin-Demo-2026", "admin"),
        ("orgadmin@example.com", "OrgAdmin-Demo-2026", "org_admin"),
        ("agent@example.com", "Agent-Demo-2026", "agent"),
        ("client@example.com", "Client-Demo-2026", "client"),
    ],
)
def test_fixture_users_can_sign_in(client, email, password, role):
    headers = bearer(client, email, password)

    assert client.get("/api/v1/auth/me", headers=headers).json()["role"] == role


def test_settings_are_read_from_the_environment():
    settings = Settings.from_env(
        {"TICKETFLOW_ACCESS_TOKEN_TTL_MINUTES": "5", "TICKETFLOW_COOKIE_SECURE": "true", "TICKETFLOW_SECRET_KEY": ""}
    )

    assert settings.access_token_ttl_minutes == 5
    assert settings.cookie_secure is True
    assert len(settings.secret_key.get_secret_value()) >= 32


def test_a_short_secret_key_is_rejected():
    with pytest.raises(ValidationError):
        Settings.from_env({"TICKETFLOW_SECRET_KEY": "corta"})


@pytest.mark.parametrize(
    "user",
    [
        {"role": "agent"},
        {"role": "admin", "organization": "Acme"},
        {"role": "client", "organization": "Inexistente"},
    ],
)
def test_inconsistent_fixtures_stop_the_startup(tmp_path, user):
    account = {"email": "x@example.com", "full_name": "X", "password": "una-clave-larga", **user}
    (tmp_path / "organizations.json").write_text('[{"name": "Acme"}]', encoding="utf-8")
    (tmp_path / "users.json").write_text(json.dumps([account]), encoding="utf-8")

    with pytest.raises(ValueError), TestClient(create_app(Settings(fixtures_dir=tmp_path, scrypt_n=2**4))):
        pass
