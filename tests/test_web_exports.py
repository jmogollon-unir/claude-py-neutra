import io
import zipfile

import pytest
from conftest import ADMIN, AGENT, CLIENT, GLOBEX
from test_web_users import sign_in


@pytest.mark.parametrize("path", ["/app/export", "/app/export/tickets?format=csv", "/app/export/monthly?month=2025-11&format=csv"])
def test_export_pages_require_a_session(client, path):
    response = client.get(path, follow_redirects=False)

    assert (response.status_code, response.headers["location"]) == (303, "/app/login")


def test_page_offers_format_and_name(client):
    sign_in(client, AGENT)

    page = client.get("/app/export").text

    assert 'name="format"' in page and 'name="filename"' in page
    assert 'name="month"' in page and 'value="2026-01"' in page


def test_clients_only_see_the_ticket_export(client):
    sign_in(client, CLIENT)

    page = client.get("/app/export").text

    assert 'action="/app/export/tickets"' in page
    assert 'action="/app/export/monthly"' not in page
    assert client.get("/app/export/monthly?month=2025-11&format=csv").status_code == 403


def test_download_from_the_panel(client):
    sign_in(client, CLIENT)

    # Empty fields are sent by the browser and ignored.
    response = client.get("/app/export/tickets?q=&status=&format=zip&filename=mis+tickets&sort=id&dir=asc")

    assert response.status_code == 200
    assert 'filename="mis tickets.zip"' in response.headers["content-disposition"]
    content = zipfile.ZipFile(io.BytesIO(response.content)).read("mis tickets.csv").decode("utf-8-sig")
    assert "La impresora" in content and "VPN" not in content


def test_global_admin_downloads_one_organization_report(client):
    sign_in(client, ADMIN)

    response = client.get(f"/app/export/monthly?month=2025-11&format=csv&organization_id={GLOBEX}&filename=")

    text = response.content.decode("utf-8-sig")
    assert "Globex" in text and "Acme" not in text


def test_form_errors_are_shown_on_the_page(client):
    sign_in(client, AGENT)

    response = client.get("/app/export/tickets?format=zip&filename=../x&q=impresora")
    assert response.status_code == 422
    assert "El nombre solo admite" in response.text and 'value="impresora"' in response.text

    response = client.get("/app/export/monthly?month=mal&format=csv")
    assert response.status_code == 422
    assert "Elige un mes válido" in response.text


def test_ticket_list_links_to_the_export_with_its_filters(client):
    sign_in(client, AGENT)

    page = client.get("/app/tickets?status=open&priority=").text
    assert 'href="/app/export?status=open"' in page

    export_page = client.get("/app/export?status=open").text
    assert '<option value="open" selected>' in export_page
