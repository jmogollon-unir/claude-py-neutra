import json
import logging

import pytest
from conftest import AGENT, API, bearer, invite, login, token_in

from ticketflow.logs import JsonFormatter, log_event, logger


class Capture(logging.Handler):
    def __init__(self):
        super().__init__()
        self.setFormatter(JsonFormatter())
        self.lines = []

    def emit(self, record):
        self.lines.append(self.format(record))

    def entries(self, event):
        return [entry for entry in map(json.loads, self.lines) if entry["event"] == event]


@pytest.fixture
def log(client):
    handler = Capture()
    logger.addHandler(handler)
    yield handler
    logger.removeHandler(handler)


def test_every_request_is_logged_as_json(client, log):
    response = client.get("/app/login")

    [entry] = log.entries("http_request")

    assert (entry["method"], entry["path"], entry["status"], entry["level"]) == ("GET", "/app/login", 200, "INFO")
    assert entry["request_id"] == response.headers["x-request-id"]
    assert entry["duration_ms"] >= 0 and entry["timestamp"].endswith("+00:00")


def test_actions_share_the_request_id(client, log):
    response = login(client, *AGENT)

    [entry] = log.entries("audit")

    assert entry["action"] == "auth.login"
    assert entry["request_id"] == response.headers["x-request-id"]


def test_the_log_holds_no_secrets_or_query_strings(client, log, mailbox):
    token = bearer(client, *AGENT)["Authorization"].split()[1]
    client.post(f"{API}/login", json={"email": AGENT[0], "password": "clave-equivocada"})
    invite(client, "nueva@example.com")
    invitation = token_in(mailbox)
    client.get(f"/app/invitations/accept?token={invitation}")

    text = "\n".join(log.lines)

    assert log.entries("email_sent")
    for secret in (token, invitation, "clave-equivocada", AGENT[1], AGENT[0], "nueva@example.com"):
        assert secret not in text


def test_unhandled_errors_are_logged_with_their_trace(client, log, monkeypatch):
    def fail(*_args):
        raise RuntimeError("fallo inesperado")

    monkeypatch.setattr("ticketflow.services.auth.AuthService.login", fail)

    response = login(client, *AGENT)

    assert response.status_code == 500
    assert response.json() == {"detail": "Error interno."}
    [entry] = log.entries("unhandled_error")
    assert entry["level"] == "ERROR" and "fallo inesperado" in entry["exception"]
    assert entry["request_id"] == response.headers["x-request-id"]


def test_one_line_per_entry(client, log):
    log_event("prueba", detail="dos\nlíneas")

    assert "\n" not in log.lines[-1]
