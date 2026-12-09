"""Email notifications, which each user can also list."""

import logging

from sqlalchemy.orm import Session

from ticketflow.clock import Clock
from ticketflow.labels import STATUS_LABELS
from ticketflow.logs import log_event
from ticketflow.models import Notification, NotificationType, Ticket, TicketStatus, User
from ticketflow.repositories.notifications import NotificationRepository
from ticketflow.services.email import EmailMessage, EmailSender


class Notifier:
    """Records notifications in the current transaction and emails them once it is committed."""

    def __init__(self, session: Session, clock: Clock, email_sender: EmailSender) -> None:
        self._clock = clock
        self._email_sender = email_sender
        self._notifications = NotificationRepository(session)
        self._outbox: list[EmailMessage] = []

    def ticket_assigned(self, ticket: Ticket, actor: User) -> None:
        self._ticket_event(
            NotificationType.TICKET_ASSIGNED,
            ticket,
            actor,
            [ticket.assignee],
            "asignado",
            f"Te han asignado el ticket n.º {ticket.id}: {ticket.title}",
        )

    def ticket_status_changed(self, ticket: Ticket, previous: TicketStatus, actor: User) -> None:
        self._ticket_event(
            NotificationType.TICKET_STATUS_CHANGED,
            ticket,
            actor,
            [ticket.creator, ticket.assignee],
            "cambio de estado",
            f"El ticket n.º {ticket.id} ({ticket.title}) ha pasado de "
            f"«{STATUS_LABELS[previous]}» a «{STATUS_LABELS[ticket.status]}».",
        )

    def invitation(self, email: str, user: User | None, subject: str, summary: str, body: str) -> None:
        """The emailed body holds the link; only the summary is stored."""
        self._store(NotificationType.INVITATION, email, user, subject, summary, ticket_id=None)
        self._outbox.append(EmailMessage(to=email, subject=subject, body=body))

    def deliver(self) -> None:
        """Send what was queued. Call after committing: a failed email must not undo the change."""
        pending, self._outbox = self._outbox, []
        for message in pending:
            try:
                self._email_sender.send(message)
            except Exception:
                log_event("email_failed", logging.ERROR, exc_info=True, subject=message.subject)
            else:
                log_event("email_sent", subject=message.subject)

    def _ticket_event(
        self,
        kind: NotificationType,
        ticket: Ticket,
        actor: User,
        candidates: list[User | None],
        what: str,
        message: str,
    ) -> None:
        # Nobody is told about their own actions, and disabled accounts get nothing.
        recipients = {
            user.id: user for user in candidates if user is not None and user.id != actor.id and user.can_sign_in
        }
        # Titles may contain line breaks, which have no place in an email header.
        subject = f"TicketFlow: {what} en el ticket n.º {ticket.id}"
        message = " ".join(message.split())
        for user in recipients.values():
            self._store(kind, user.email, user, subject, message, ticket.id)
            self._outbox.append(EmailMessage(to=user.email, subject=subject, body=message))

    def _store(
        self,
        kind: NotificationType,
        email: str,
        user: User | None,
        subject: str,
        message: str,
        ticket_id: int | None,
    ) -> None:
        self._notifications.add(
            Notification(
                user_id=user.id if user else None,
                recipient_email=email,
                type=kind,
                subject=subject,
                message=message[:600],
                ticket_id=ticket_id,
                created_at=self._clock.now(),
            )
        )


class NotificationService:
    def __init__(self, session: Session) -> None:
        self._notifications = NotificationRepository(session)

    def list_for(self, actor: User, page: int, page_size: int) -> tuple[list[Notification], int]:
        return self._notifications.list_for_user(actor.id, page, page_size)
