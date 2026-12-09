"""Turn tables of values into CSV, PDF and ZIP files. Knows nothing about tickets."""

import csv
import io
import zipfile
from collections.abc import Iterable, Sequence
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle

# A spreadsheet runs a cell that starts like this as a formula.
FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r", "＝", "＋", "－", "＠")


def _safe_cell(value: object) -> object:
    if isinstance(value, str) and value.startswith(FORMULA_STARTS):
        return "'" + value
    return value


def render_csv(headers: Sequence[str], rows: Iterable[Sequence[object]]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(headers)
    writer.writerows([_safe_cell(value) for value in row] for row in rows)
    # The byte order mark makes spreadsheet programs read the accents correctly.
    return buffer.getvalue().encode("utf-8-sig")


def _pdf_text(value: object) -> str:
    # The standard PDF fonts only cover Western European characters; the rest become "?".
    # Escaped because Paragraph reads its text as markup.
    return escape(str(value).encode("cp1252", errors="replace").decode("cp1252"))


def render_pdf(
    title: str,
    subtitle: str,
    headers: Sequence[str],
    rows: Iterable[Sequence[object]],
    column_widths: Sequence[float],
) -> bytes:
    """A titled table on A4. Widths are fractions of the page width and must add up to 1."""
    styles = getSampleStyleSheet()
    cell = styles["BodyText"]
    buffer = io.BytesIO()
    margin = 15 * mm
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        title=title,
        leftMargin=margin,
        rightMargin=margin,
        topMargin=margin,
        bottomMargin=margin,
    )
    data = [[Paragraph(f"<b>{_pdf_text(header)}</b>", cell) for header in headers]]
    data += [[Paragraph(_pdf_text(value), cell) for value in row] for row in rows]
    table = LongTable(data, colWidths=[document.width * width for width in column_widths], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                ("BACKGROUND", (0, 0), (-1, 0), colors.whitesmoke),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    document.build(
        [
            Paragraph(_pdf_text(title), styles["Title"]),
            Paragraph(_pdf_text(subtitle), styles["Normal"]),
            Spacer(1, 6 * mm),
            table,
        ]
    )
    return buffer.getvalue()


def render_zip(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()
