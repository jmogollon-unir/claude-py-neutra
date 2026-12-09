"""Outgoing email. This project only ships an in-memory implementation."""

from dataclasses import dataclass
from typing import Protocol

from ticketflow.logs import log_event


@dataclass(frozen=True)
class EmailMessage:
    to: str
    subject: str
    body: str


class EmailSender(Protocol):
    def send(self, message: EmailMessage) -> None: ...


class InMemoryEmailSender:
    def __init__(self, log_messages: bool = False) -> None:
        self.outbox: list[EmailMessage] = []
        self._log_messages = log_messages

    def send(self, message: EmailMessage) -> None:
        self.outbox.append(message)
        if self._log_messages:
            log_event("email_message", to=message.to, subject=message.subject, body=message.body)
