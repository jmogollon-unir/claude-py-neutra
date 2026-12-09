"""Source of the current time, injectable so tests can move it forward."""

from datetime import UTC, datetime


class Clock:
    def now(self) -> datetime:
        return datetime.now(UTC)
