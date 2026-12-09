import pytest
from conftest import bearer
from pydantic import ValidationError

from ticketflow.config import Settings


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
