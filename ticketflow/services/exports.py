"""Downloadable files with tickets and monthly reports."""

from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy.orm import Session

from ticketflow.clock import Clock
from ticketflow.errors import ExportTooLarge
from ticketflow.labels import PRIORITY_LABELS, STATUS_LABELS
from ticketflow.models import AuditAction, Ticket, User
from ticketflow.repositories.tickets import TicketRepository
from ticketflow.schemas.export import ExportFormat, MonthlyReportExportQuery, TicketExportQuery
from ticketflow.services.audit import AuditRecorder
from ticketflow.services.renderers import render_csv, render_pdf, render_zip
from ticketflow.services.reports import ReportService
from ticketflow.services.tickets import scope_of

MEDIA_TYPES = {
    ExportFormat.CSV: "text/csv; charset=utf-8",
    ExportFormat.PDF: "application/pdf",
    ExportFormat.ZIP: "application/zip",
}
CSV_HEADERS = [
    "Número",
    "Organización",
    "Título",
    "Descripción",
    "Prioridad",
    "Estado",
    "Categoría",
    "Etiquetas",
    "Creador",
    "Agente",
    "Creado (UTC)",
    "Actualizado (UTC)",
    "Cerrado (UTC)",
]


@dataclass(frozen=True)
class ExportFile:
    name: str
    media_type: str
    content: bytes


class ExportService:
    def __init__(self, session: Session, clock: Clock, max_rows: int) -> None:
        self._session = session
        self._clock = clock
        self._audit = AuditRecorder(session, clock)
        self._max_rows = max_rows
        self._tickets = TicketRepository(session)
        self._reports = ReportService(session)

    def tickets(self, actor: User, query: TicketExportQuery) -> ExportFile:
        tickets = self._tickets.find_all(scope_of(actor), query, limit=self._max_rows + 1)
        if len(tickets) > self._max_rows:
            raise ExportTooLarge

        def as_csv() -> bytes:
            return render_csv(CSV_HEADERS, [_csv_row(ticket) for ticket in tickets])

        def as_pdf() -> bytes:
            now = self._clock.now()
            return render_pdf(
                "Resumen de tickets",
                f"Generado el {now:%d/%m/%Y %H:%M} UTC. Tickets: {len(tickets)}.",
                ["Título", "Estado", "Prioridad", "Fecha"],
                [
                    [
                        ticket.title,
                        STATUS_LABELS[ticket.status],
                        PRIORITY_LABELS[ticket.priority],
                        f"{ticket.created_at:%d/%m/%Y}",
                    ]
                    for ticket in tickets
                ],
                [0.55, 0.17, 0.14, 0.14],
            )

        name = query.filename or f"tickets-{self._clock.now():%Y-%m-%d}"
        file = _build(query.format, name, as_csv, as_pdf)
        filters = query.model_dump(mode="json", exclude={"format", "filename"}, exclude_defaults=True)
        self._record(
            AuditAction.TICKETS_EXPORTED, actor, file, {"filters": filters, "count": len(tickets)}
        )
        return file

    def monthly_report(self, actor: User, query: MonthlyReportExportQuery) -> ExportFile:
        report = self._reports.monthly(actor, query.month, query.organization_id)
        headers = ["Organización", "Agente", "Abiertos", "Cerrados"]
        rows = [
            [row.organization_name, row.agent_name or "Sin asignar", row.opened, row.closed]
            for row in report.rows
        ]

        def as_csv() -> bytes:
            return render_csv(headers, rows)

        def as_pdf() -> bytes:
            return render_pdf(
                f"Resumen mensual {report.month}",
                f"Tickets abiertos: {report.total_opened}. Tickets cerrados: {report.total_closed}.",
                headers,
                rows,
                [0.34, 0.38, 0.14, 0.14],
            )

        name = query.filename or f"informe-mensual-{report.month}"
        file = _build(query.format, name, as_csv, as_pdf)
        self._record(
            AuditAction.REPORT_EXPORTED,
            actor,
            file,
            {"month": query.month, "organization_id": query.organization_id},
        )
        return file

    def _record(self, action: AuditAction, actor: User, file: ExportFile, data: dict) -> None:
        self._audit.record(
            action,
            actor,
            organization_id=actor.organization_id,
            data={"file": file.name, **data},
        )
        self._session.commit()


def _build(
    file_format: ExportFormat, name: str, as_csv: Callable[[], bytes], as_pdf: Callable[[], bytes]
) -> ExportFile:
    if file_format == ExportFormat.CSV:
        content = as_csv()
    elif file_format == ExportFormat.PDF:
        content = as_pdf()
    else:
        content = render_zip({f"{name}.csv": as_csv(), f"{name}.pdf": as_pdf()})
    return ExportFile(f"{name}.{file_format}", MEDIA_TYPES[file_format], content)


def _csv_row(ticket: Ticket) -> list[object]:
    def timestamp(value) -> str:
        return f"{value:%Y-%m-%d %H:%M:%S}" if value else ""

    return [
        ticket.id,
        ticket.organization.name,
        ticket.title,
        ticket.description,
        PRIORITY_LABELS[ticket.priority],
        STATUS_LABELS[ticket.status],
        ticket.category,
        ", ".join(ticket.tags),
        ticket.creator_name,
        ticket.assignee_name or "",
        timestamp(ticket.created_at),
        timestamp(ticket.updated_at),
        timestamp(ticket.closed_at),
    ]
