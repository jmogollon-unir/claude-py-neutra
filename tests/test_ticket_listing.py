import pytest
from conftest import ADMIN, AGENT, bearer, me

from ticketflow.schemas.ticket import TicketRead, TicketSort
from ticketflow.text import fold

TICKETS = "/api/v1/tickets"
PRIORITIES = ["low", "medium", "high", "urgent"]
STATUSES = ["open", "in_progress", "on_hold", "resolved", "closed"]


def search(client, account=ADMIN, **params):
    return client.get(TICKETS, params=params, headers=bearer(client, *account))


def found(client, **params):
    response = search(client, **params)
    assert response.status_code == 200, response.text
    return sorted(ticket["id"] for ticket in response.json()["items"])


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("impresora", [2]),  # title
        ("contraseña", [1]),  # description
        ("CAIDA", [3]),  # no accent, other case
        ("facturación", [6]),
        ("100%", [6]),
        ("%", [6]),  # a wildcard is searched literally
        ("_", []),
        ("' OR 1=1 --", []),
        ("no existe", []),
        ("   ", [1, 2, 3, 4, 5, 6]),
    ],
)
def test_free_text_search(client, text, expected):
    assert found(client, q=text) == expected


@pytest.mark.parametrize(
    ("filters", "expected"),
    [
        ({"status": "open"}, [1, 5]),
        ({"priority": "high"}, [1, 5]),
        ({"category": "Hardware"}, [2, 4]),
        ({"tag": "ACCESO"}, [1, 3]),
        ({"tag": "acces"}, []),
        ({"organization_id": 2}, [5, 6]),
        ({"created_from": "2025-11-12"}, [3, 4, 5, 6]),
        ({"created_to": "2025-11-12"}, [1, 2, 5]),
        ({"created_from": "2025-11-12", "created_to": "2025-11-12"}, [5]),
        ({"created_to": "9999-12-31"}, [1, 2, 3, 4, 5, 6]),
        ({"status": "open", "priority": "high", "category": "red"}, [5]),
        ({"tag": "red", "created_to": "2025-11-15", "q": "vpn"}, [5]),
        ({"status": "closed", "priority": "urgent"}, []),
    ],
)
def test_filters_combine(client, filters, expected):
    assert found(client, **filters) == expected


def test_filter_by_agent(client):
    agent_id = me(client, AGENT)["id"]

    assert found(client, assignee_id=agent_id) == [2, 3]
    assert found(client, assignee_id=agent_id, status="on_hold") == [3]


def test_every_field_of_a_ticket_can_be_sorted_by(client):
    assert {field.value for field in TicketSort} == set(TicketRead.model_fields)


def sort_value(field, ticket):
    value = ticket[field]
    if field == "priority":
        return PRIORITIES.index(value)
    if field == "status":
        return STATUSES.index(value)
    if field == "tags":
        return fold(min(value)) if value else None
    return fold(value) if isinstance(value, str) else value


@pytest.mark.parametrize("direction", ["asc", "desc"])
@pytest.mark.parametrize("field", [field.value for field in TicketSort])
def test_sorting(client, field, direction):
    items = search(client, sort=field, dir=direction).json()["items"]

    assert len(items) == 6
    descending = direction == "desc"
    # Ties are broken by id in the same direction, and empty values always go last.
    with_value = [ticket for ticket in items if sort_value(field, ticket) is not None]
    expected = sorted(with_value, key=lambda t: (sort_value(field, t), t["id"]), reverse=descending)
    empty = sorted(
        (ticket for ticket in items if sort_value(field, ticket) is None),
        key=lambda t: t["id"],
        reverse=descending,
    )
    assert [t["id"] for t in items] == [t["id"] for t in expected + empty]


def test_newest_first_by_default(client):
    assert [ticket["id"] for ticket in search(client).json()["items"]] == [6, 4, 3, 5, 2, 1]


@pytest.mark.parametrize(
    "params",
    [
        {"sort": "password_hash"},
        {"sort": "id; DROP TABLE tickets"},
        {"sort": "id", "dir": "sideways"},
        {"status": "abierto"},
        {"priority": ""},
        {"created_from": "ayer"},
        {"created_from": "2025-12-01", "created_to": "2025-11-01"},
        {"page": 0},
        {"page_size": 101},
        {"assignee_id": 2**63},
        {"ordenar": "id"},
    ],
)
def test_invalid_parameters_are_rejected(client, params):
    assert search(client, **params).status_code == 422


def test_pagination(client):
    pages = [search(client, sort="id", dir="asc", page=page, page_size=4).json() for page in (1, 2, 3)]

    assert [[ticket["id"] for ticket in page["items"]] for page in pages] == [[1, 2, 3, 4], [5, 6], []]
    assert [(page["total"], page["pages"], page["page"]) for page in pages] == [(6, 2, 1), (6, 2, 2), (6, 2, 3)]


def test_the_total_counts_every_match_not_just_the_page(client):
    body = search(client, status="open", page_size=1).json()

    assert (len(body["items"]), body["total"], body["pages"]) == (1, 2, 2)
