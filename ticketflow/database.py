"""In-memory SQLite engine shared by the whole application."""

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from ticketflow.models import Base
from ticketflow.text import fold


class Database:
    """One in-memory database behind a single connection.

    Because the connection is shared, only one session may be in use at a time.
    The web layer guarantees it (see ``routers.dependencies.SessionDep``).
    """

    def __init__(self) -> None:
        self.engine: Engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
            # Keeps values such as password hashes out of error messages, and so out of the log.
            hide_parameters=True,
        )
        event.listen(self.engine, "connect", _prepare_connection)
        self._session_factory = sessionmaker(self.engine, expire_on_commit=False)

    def create_schema(self) -> None:
        Base.metadata.create_all(self.engine)

    def session(self) -> Session:
        return self._session_factory()

    def dispose(self) -> None:
        self.engine.dispose()


def _prepare_connection(dbapi_connection, _connection_record) -> None:
    dbapi_connection.execute("PRAGMA foreign_keys=ON")
    dbapi_connection.create_function("fold", 1, fold, deterministic=True)
