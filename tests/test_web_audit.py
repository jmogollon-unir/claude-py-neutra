import pytest
from conftest import ADMIN, AGENT, CLIENT, ORG_ADMIN, OTHER_ORG_ADMIN, bearer
from test_web_users import sign_in


def test_the_page_requires_a_session(client):
    response = client.get("/app/audit", follow_redirects=False)

    assert (response.status_code, response.headers["location"]) == (303, "/app/login")


@pytest.mark.parametrize("account", [AGENT, CLIENT])
def test_only_administrators(client, account):
    sign_in(client, account)

    assert 'href="/app/audit"' not in client.get("/app").text
    assert client.get("/app/audit").status_code == 403


def test_organization_admin_sees_their_organization(client):
    bearer(client, *AGENT)
    bearer(client, *OTHER_ORG_ADMIN)
    sign_in(client, ORG_ADMIN)
    assert 'href="/app/audit"' in client.get("/app").text

    page = client.get("/app/audit").text

    assert AGENT[0] in page and "Inicio de sesión" in page
    assert OTHER_ORG_ADMIN[0] not in page and 'name="organization_id"' not in page


def test_filters_pagination_and_escaping(client):
    headers = bearer(client, *CLIENT)
    ticket = {"title": "<script>x</script>", "description": "d"}
    client.post("/api/v1/tickets", json=ticket, headers=headers)
    sign_in(client, ADMIN)

    page = client.get("/app/audit?action=ticket.created&actor=&date_from=").text
    assert "1 registro<" in page and "<script>x" not in page and "&lt;script&gt;" in page

    page = client.get("/app/audit?page_size=2").text
    assert "Página 1 de 2" in page and 'href="/app/audit?page_size=2&amp;page=2"' in page

    response = client.get("/app/audit?date_from=2026-02-01&date_to=2026-01-01")
    assert response.status_code == 422 and "La fecha final" in response.text
