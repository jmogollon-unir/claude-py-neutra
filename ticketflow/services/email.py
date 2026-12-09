"""Outgoing email. This project only ships an in-memory implementation."""

import logging
from dataclasses import dataclass
from typing import Protocol

logger = logging.getLogger("uvicorn.error")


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
            logger.info("Email to %s | %s\n%s", message.to, message.subject, message.body)
