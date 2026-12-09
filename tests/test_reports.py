import csv
import io
import zipfile

import pytest
from conftest import (
    ACME,
    ADMIN,
    AGENT,
    CLIENT,
    GLOBEX,
    ORG_ADMIN,
    OTHER_ORG_ADMIN,
    bearer,
    join,
    me,
)
from pypdf import PdfReader

REPORT = "/api/v1/reports/monthly"


def report(client, account=ORG_ADMIN, month="2025-11", **params):
    return client.get(REPORT, params={"month": month, **params}, headers=bearer(client, *account))


def figures(client, account=ORG_ADMIN, month="2025-11", **params):
    response = report(client, account, month, **params)
    assert response.status_code == 200, response.text
    return {row["agent_name"]: (row["opened"], row["closed"]) for row in response.json()["rows"]}


def set_status(client, ticket_id, status, account=ORG_ADMIN):
    url = f"/api/v1/tickets/{ticket_id}/status"
    return client.put(url, json={"status": status}, headers=bearer(client, *account)).json()


def test_opened_tickets_are_those_created_in_the_month(client):
    body = report(client).json()

    assert figures(client) == {"Alicia Agente": (2, 0), None: (1, 0)}
    assert (body["month"], body["total_opened"], body["total_closed"]) == ("2025-11", 3, 0)
    # Ticket 4 was created and closed in December without an agent.
    assert figures(client, month="2025-12") == {"Alicia Agente": (0, 0), None: (1, 1)}
    assert figures(client, month="2024-01") == {"Alicia Agente": (0, 0)}


def test_closing_a_ticket_counts_in_the_month_it_happens(client, clock):
    assert set_status(client, 2, "closed")["closed_at"] == "2026-01-01T12:00:00Z"

    assert figures(client, month="2026-01") == {"Alicia Agente": (0, 1)}
    assert figures(client)["Alicia Agente"] == (2, 0)

    # Saving it as closed again keeps the original date.
    clock.advance(days=40)
    assert set_status(client, 2, "closed")["closed_at"] == "2026-01-01T12:00:00Z"


def test_resolved_is_not_closed_and_reopening_clears_the_date(client):
    set_status(client, 2, "resolved")
    assert figures(client, month="2026-01") == {"Alicia Agente": (0, 0)}

    set_status(client, 2, "closed")
    assert set_status(client, 2, "open")["closed_at"] is None
    assert figures(client, month="2026-01") == {"Alicia Agente": (0, 0)}


def test_month_boundaries_are_in_utc(client, clock):
    clock.current = clock.current.replace(day=31, hour=23, minute=59, second=59)
    set_status(client, 2, "closed")
    clock.advance(seconds=1)
    set_status(client, 3, "closed")

    assert figures(client, month="2026-01")["Alicia Agente"] == (0, 1)
    assert figures(client, month="2026-02")["Alicia Agente"] == (0, 1)


def test_active_agents_appear_even_without_tickets(client, mailbox):
    join(client, mailbox, "zoe@example.com", "agent")

    assert figures(client)["zoe"] == (0, 0)


def test_a_deactivated_agent_keeps_the_work_they_finished(client):
    set_status(client, 2, "closed")
    agent_id = me(client, AGENT)["id"]
    url = f"/api/v1/organizations/{ACME}/users/{agent_id}/deactivate"
    client.post(url, headers=bearer(client, *ORG_ADMIN))

    # The closed one stays theirs; the pending one is released.
    assert figures(client) == {"Alicia Agente": (1, 0), None: (2, 0)}
    assert figures(client, month="2026-01") == {"Alicia Agente": (0, 1)}
    assert figures(client, month="2024-01") == {}


@pytest.mark.parametrize(
    ("account", "organizations"),
    [(ADMIN, {ACME, GLOBEX}), (ORG_ADMIN, {ACME}), (AGENT, {ACME}), (OTHER_ORG_ADMIN, {GLOBEX})],
)
def test_report_visibility(client, account, organizations):
    rows = report(client, account).json()["rows"]

    assert {row["organization_id"] for row in rows} == organizations


def test_report_permissions(client):
    assert report(client, CLIENT).status_code == 403
    assert report(client, AGENT, organization_id=GLOBEX).status_code == 404
    assert report(client, ADMIN, organization_id=999).status_code == 404
    assert {row["organization_id"] for row in report(client, ADMIN, organization_id=GLOBEX).json()["rows"]} == {GLOBEX}
    assert client.get(REPORT, params={"month": "2025-11"}).status_code == 401


@pytest.mark.parametrize("month", ["2025-13", "2025-00", "2025-1", "noviembre", "9999-12", ""])
def test_invalid_months(client, month):
    assert report(client, month=month).status_code == 422


@pytest.mark.parametrize("file_format", ["csv", "pdf", "zip"])
def test_export_the_monthly_report(client, file_format):
    params = {"month": "2025-11", "format": file_format}

    response = client.get(f"{REPORT}/export", params=params, headers=bearer(client, *ORG_ADMIN))

    assert response.status_code == 200
    assert f'filename="informe-mensual-2025-11.{file_format}"' in response.headers["content-disposition"]
    content = response.content
    if file_format == "zip":
        archive = zipfile.ZipFile(io.BytesIO(content))
        assert archive.namelist() == ["informe-mensual-2025-11.csv", "informe-mensual-2025-11.pdf"]
        content = archive.read("informe-mensual-2025-11.csv")
    if file_format == "pdf":
        text = " ".join(PdfReader(io.BytesIO(content)).pages[0].extract_text().split())
        assert "Resumen mensual 2025-11" in text and "Alicia Agente 2 0" in text and "Globex" not in text
    else:
        rows = list(csv.reader(io.StringIO(content.decode("utf-8-sig"))))
        assert rows == [
            ["Organización", "Agente", "Abiertos", "Cerrados"],
            ["Acme Soporte", "Alicia Agente", "2", "0"],
            ["Acme Soporte", "Sin asignar", "1", "0"],
        ]


def test_clients_cannot_export_the_report(client):
    params = {"month": "2025-11", "format": "csv"}

    assert client.get(f"{REPORT}/export", params=params, headers=bearer(client, *CLIENT)).status_code == 403
