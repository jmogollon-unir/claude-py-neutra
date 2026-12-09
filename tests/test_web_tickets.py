import pytest
from conftest import ACME, ADMIN, AGENT, CLIENT, GLOBEX, bearer, me
from test_web_auth import post
from test_web_users import sign_in

FIELDS = {"title": "Ratón roto", "description": "No responde.", "priority": "low", "category": "hardware"}


def api_ticket(client, ticket_id):
    return client.get(f"/api/v1/tickets/{ticket_id}", headers=bearer(client, *ADMIN)).json()


@pytest.mark.parametrize("path", ["/app/tickets", "/app/tickets/new", "/app/tickets/1/edit"])
def test_ticket_pages_require_a_session(client, path):
    response = client.get(path, follow_redirects=False)

    assert (response.status_code, response.headers["location"]) == (303, "/app/login")


def test_client_list_shows_only_their_tickets(client):
    sign_in(client, CLIENT)

    page = client.get("/app/tickets").text

    assert "La impresora" in page and "2 tickets" in page
    assert "Caída del servidor" not in page and "La VPN" not in page
    assert 'name="assignee_id"' not in page and 'name="organization_id"' not in page


def test_agent_searches_filters_and_paginates(client):
    sign_in(client, AGENT)
    # The form submits every field, most of them empty.
    page = client.get("/app/tickets?q=impresora&status=&priority=&assignee_id=&created_from=&sort=title&dir=asc")
    assert page.status_code == 200
    assert "1 ticket<" in page.text and "La impresora" in page.text
    assert 'value="impresora"' in page.text and 'value="title" selected' in page.text

    page = client.get("/app/tickets?page_size=3&sort=id&dir=asc&utm=x").text
    assert "Página 1 de 2" in page
    assert 'href="/app/tickets?page_size=3&amp;sort=id&amp;dir=asc&amp;page=2"' in page


def test_list_reports_invalid_filters(client):
    sign_in(client, AGENT)

    response = client.get("/app/tickets?created_from=2025-12-01&created_to=2025-11-01&sort=nada")

    assert response.status_code == 422
    assert "La fecha final" in response.text and "No se puede ordenar" in response.text


def test_global_admin_filters_by_organization(client):
    sign_in(client, ADMIN)

    page = client.get(f"/app/tickets?organization_id={GLOBEX}").text

    assert "La VPN" in page and "La impresora" not in page


def test_client_creates_and_edits(client):
    sign_in(client, CLIENT)
    assert 'name="organization_id"' not in client.get("/app/tickets/new").text

    response = post(client, "/app/tickets/new", **FIELDS, tags="usb, Periférico,, ")
    assert response.headers["location"] == "/app/tickets?created=1"
    assert "Ratón roto" in client.get(response.headers["location"]).text

    page = client.get("/app/tickets/7/edit").text
    assert 'value="periférico, usb"' in page
    assert 'name="status"' not in page and 'name="assignee_id"' not in page

    response = post(client, "/app/tickets/7/edit", **{**FIELDS, "title": "Ratón muy roto"}, tags="usb")
    assert response.headers["location"] == "/app/tickets?updated=1"
    ticket = api_ticket(client, 7)
    assert (ticket["title"], ticket["tags"]) == ("Ratón muy roto", ["usb"])


def test_global_admin_creates_in_the_chosen_organization(client):
    sign_in(client, ADMIN)
    assert 'name="organization_id"' in client.get("/app/tickets/new").text

    assert post(client, "/app/tickets/new", **FIELDS, organization_id=GLOBEX).status_code == 303
    assert api_ticket(client, 7)["organization_id"] == GLOBEX


def test_agent_changes_status_and_assignee_together(client):
    agent_id = me(client, AGENT)["id"]
    sign_in(client, AGENT)
    page = client.get("/app/tickets/1/edit").text
    assert 'name="status"' in page and 'name="assignee_id"' in page

    response = post(client, "/app/tickets/1/edit", **FIELDS, status="in_progress", assignee_id=agent_id)

    assert response.status_code == 303
    ticket = api_ticket(client, 1)
    assert (ticket["status"], ticket["assignee_id"], ticket["title"]) == ("in_progress", agent_id, "Ratón roto")


def test_a_rejected_form_changes_nothing(client):
    sign_in(client, AGENT)
    before = api_ticket(client, 1)

    response = post(client, "/app/tickets/1/edit", **FIELDS, status="closed", assignee_id=999)
    assert response.status_code == 422
    assert "agente activo" in response.text and 'value="Ratón roto"' in response.text

    response = post(client, "/app/tickets/1/edit", **{**FIELDS, "title": " "}, status="closed")
    assert response.status_code == 422
    assert api_ticket(client, 1) == before


def test_client_cannot_force_staff_fields_or_reach_hidden_tickets(client):
    sign_in(client, CLIENT)

    assert post(client, "/app/tickets/1/edit", **FIELDS, status="closed").status_code == 403
    assert client.get("/app/tickets/3/edit").status_code == 404
    assert post(client, "/app/tickets/3/edit", **FIELDS).status_code == 404
    assert post(client, "/app/tickets/new", **FIELDS, organization_id=GLOBEX).status_code == 404
    assert api_ticket(client, 1)["status"] == "open"
    assert api_ticket(client, 3)["title"] == "Caída del servidor de ficheros"


def test_ticket_content_is_escaped(client):
    sign_in(client, CLIENT)
    post(client, "/app/tickets/new", **{**FIELDS, "title": "<script>x</script>", "description": "</textarea><b>"})

    assert "<script>x" not in client.get("/app/tickets").text
    assert "</textarea><b>" not in client.get("/app/tickets/7/edit").text


def test_ticket_forms_require_csrf(client):
    sign_in(client, CLIENT)

    assert client.post("/app/tickets/new", data=FIELDS).status_code == 403
    assert client.post("/app/tickets/1/edit", data=FIELDS).status_code == 403
    assert api_ticket(client, 1)["organization_id"] == ACME
