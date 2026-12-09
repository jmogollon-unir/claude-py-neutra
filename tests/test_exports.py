import csv
import io
import zipfile

import pytest
from conftest import ACME, ADMIN, AGENT, CLIENT, GLOBEX, ORG_ADMIN, OTHER_ORG_ADMIN, bearer
from pypdf import PdfReader

from ticketflow.config import Settings
from ticketflow.main import create_app

EXPORT = "/api/v1/exports/tickets"


def export(client, account=ADMIN, **params):
    params.setdefault("format", "csv")
    return client.get(EXPORT, params=params, headers=bearer(client, *account))


def rows_of(content: bytes) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(content.decode("utf-8-sig"))))


def ids_of(content: bytes) -> list[int]:
    return [int(row["Número"]) for row in rows_of(content)]


def pdf_text(content: bytes) -> str:
    return "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(content)).pages)


def add_ticket(client, account=CLIENT, **fields):
    payload = {"title": "Nuevo", "description": "Texto", **fields}
    response = client.post("/api/v1/tickets", json=payload, headers=bearer(client, *account))
    assert response.status_code == 201
    return response.json()


def test_csv_has_every_field(client):
    response = export(client, sort="id", dir="asc")

    assert response.status_code == 200
    assert response.headers["content-type"] == "text/csv; charset=utf-8"
    assert response.headers["cache-control"] == "no-store"
    assert response.content.startswith(b"\xef\xbb\xbf")
    second = rows_of(response.content)[1]
    assert second == {
        "Número": "2",
        "Organización": "Acme Soporte",
        "Título": "La impresora de la segunda planta no imprime",
        "Descripción": "Los trabajos se quedan en cola y no sale nada.",
        "Prioridad": "Media",
        "Estado": "En progreso",
        "Categoría": "hardware",
        "Etiquetas": "impresora",
        "Creador": "Carlos Cliente",
        "Agente": "Alicia Agente",
        "Creado (UTC)": "2025-11-10 11:00:00",
        "Actualizado (UTC)": "2025-11-10 11:00:00",
        "Cerrado (UTC)": "",
    }


@pytest.mark.parametrize(
    "filters",
    [
        {},
        {"q": "CAIDA"},
        {"status": "open", "priority": "high"},
        {"tag": "red", "created_to": "2025-11-15"},
        {"category": "hardware", "sort": "priority", "dir": "asc"},
        {"assignee_id": 3, "sort": "title"},
        {"organization_id": GLOBEX},
    ],
)
def test_export_uses_the_same_rules_as_the_listing(client, filters):
    listing = client.get("/api/v1/tickets", params=filters, headers=bearer(client, *ADMIN)).json()

    assert ids_of(export(client, **filters).content) == [item["id"] for item in listing["items"]]


def test_export_is_not_limited_to_one_page(client):
    for _ in range(20):
        add_ticket(client)

    assert len(rows_of(export(client).content)) == 26


@pytest.mark.parametrize(
    ("account", "expected"),
    [
        (ADMIN, [1, 2, 3, 4, 5, 6]),
        (ORG_ADMIN, [1, 2, 3, 4]),
        (AGENT, [1, 2, 3, 4]),
        (CLIENT, [1, 2]),
        (OTHER_ORG_ADMIN, [5, 6]),
    ],
)
def test_every_format_respects_visibility(client, account, expected):
    titles = {row["Número"]: row["Título"] for row in rows_of(export(client).content)}
    hidden = [title for number, title in titles.items() if int(number) not in expected]
    zipped = zipfile.ZipFile(io.BytesIO(export(client, account, format="zip", filename="a").content))
    pdf = " ".join(pdf_text(export(client, account, format="pdf").content).split())

    assert sorted(ids_of(export(client, account).content)) == expected
    assert sorted(ids_of(zipped.read("a.csv"))) == expected
    assert f"Tickets: {len(expected)}." in pdf
    assert not [title for title in hidden if title[:20] in pdf or title[:20] in pdf_text(zipped.read("a.pdf"))]


def test_filters_cannot_widen_an_export(client):
    assert ids_of(export(client, CLIENT, organization_id=GLOBEX).content) == []
    assert ids_of(export(client, AGENT, q="VPN").content) == []


def test_pdf_summarises_title_status_priority_and_date(client):
    response = export(client, format="pdf", status="in_progress")

    assert response.headers["content-type"] == "application/pdf"
    text = " ".join(pdf_text(response.content).split())
    for expected in ("Resumen de tickets", "Título Estado Prioridad Fecha", "En progreso", "Media", "10/11/2025"):
        assert expected in text
    assert "Los trabajos se quedan en cola" not in text


def test_pdf_copes_with_markup_long_words_and_other_alphabets(client):
    add_ticket(client, title="<b>no es negrita</b> & </para> ñ 漢字", category="x")
    add_ticket(client, title="a" * 200, category="x")

    response = export(client, format="pdf", category="x")

    text = pdf_text(response.content)
    assert "<b>no es negrita</b> & </para> ñ ??" in " ".join(text.split())
    assert text.count("a") >= 200


def test_long_pdf_repeats_the_header_on_every_page(client):
    for number in range(60):
        add_ticket(client, title=f"Ticket de relleno {number}")

    pages = PdfReader(io.BytesIO(export(client, format="pdf").content)).pages

    assert len(pages) > 1
    assert all("Prioridad" in page.extract_text() for page in pages)


def test_empty_export(client):
    assert rows_of(export(client, q="no existe").content) == []
    assert "Tickets: 0." in pdf_text(export(client, q="no existe", format="pdf").content)


def test_zip_holds_a_csv_and_a_pdf_named_by_the_user(client):
    response = export(client, format="zip", filename="Incidencias de año")

    assert response.headers["content-type"] == "application/zip"
    assert response.headers["content-disposition"] == (
        'attachment; filename="Incidencias de a_o.zip"; '
        "filename*=UTF-8''Incidencias%20de%20a%C3%B1o.zip"
    )
    archive = zipfile.ZipFile(io.BytesIO(response.content))
    assert archive.testzip() is None
    assert archive.namelist() == ["Incidencias de año.csv", "Incidencias de año.pdf"]
    assert len(rows_of(archive.read("Incidencias de año.csv"))) == 6
    assert archive.read("Incidencias de año.pdf").startswith(b"%PDF")


@pytest.mark.parametrize(
    ("filename", "expected"),
    [(None, "tickets-2026-01-01.csv"), ("informe", "informe.csv"), ("informe.CSV", "informe.csv"), ("v1.2", "v1.2.csv")],
)
def test_file_names(client, filename, expected):
    params = {} if filename is None else {"filename": filename}

    assert f'filename="{expected}"' in export(client, **params).headers["content-disposition"]


@pytest.mark.parametrize(
    "filename", ["../secreto", "a/b", "a\\b", ".oculto", "a..b", "fin.", 'a"b', "a\r\nSet-Cookie: x=1", "a;b", "x" * 101, "  "]
)
def test_dangerous_file_names_are_rejected(client, filename):
    assert export(client, format="zip", filename=filename).status_code == 422


@pytest.mark.parametrize("title", ["=1+1", "+34 600", "-2", "@SUM(A1)", "＝1+1"])
def test_csv_cells_cannot_become_formulas(client, title):
    add_ticket(client, title=title, category="x", tags=["=cmd"])

    row = rows_of(export(client, category="x").content)[0]

    assert row["Título"] == f"'{title}"
    assert row["Etiquetas"] == "'=cmd"


@pytest.mark.parametrize("params", [{"format": "xlsx"}, {"page": 2}, {"page_size": 1}, {"sort": "password_hash"}])
def test_invalid_export_parameters(client, params):
    assert export(client, **params).status_code == 422


def test_format_is_required(client):
    assert client.get(EXPORT, headers=bearer(client, *ADMIN)).status_code == 422


def test_export_requires_a_session(client):
    assert client.get(EXPORT, params={"format": "csv"}).status_code == 401


def test_too_large_exports_are_refused_instead_of_cut(clock):
    from fastapi.testclient import TestClient

    app = create_app(Settings(scrypt_n=2**4, export_max_rows=3), clock=clock)
    with TestClient(app) as client:
        assert export(client, ADMIN).status_code == 422
        assert len(rows_of(export(client, ADMIN, status="open").content)) == 2
        assert export(client, CLIENT).status_code == 200
