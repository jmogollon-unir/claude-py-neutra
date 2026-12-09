"""Application factory."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from ticketflow.clock import Clock
from ticketflow.config import Settings
from ticketflow.database import Database
from ticketflow.errors import DomainError, NotAuthenticated
from ticketflow.routers.api import auth as api_auth
from ticketflow.routers.api import organizations as api_organizations
from ticketflow.routers.api import reports as api_reports
from ticketflow.routers.api import tickets as api_tickets
from ticketflow.routers.api import users as api_users
from ticketflow.routers.web import auth as web_auth
from ticketflow.routers.web import exports as web_exports
from ticketflow.routers.web import tickets as web_tickets
from ticketflow.routers.web import users as web_users
from ticketflow.routers.web.common import redirect, render
from ticketflow.security import PasswordHasher
from ticketflow.services.email import EmailSender, InMemoryEmailSender
from ticketflow.services.fixtures import load_fixtures


def create_app(
    settings: Settings | None = None,
    clock: Clock | None = None,
    email_sender: EmailSender | None = None,
) -> FastAPI:
    settings = settings or Settings.from_env()
    clock = clock or Clock()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        database = Database()
        try:
            database.create_schema()
            if settings.load_fixtures:
                with database.session() as session:
                    load_fixtures(session, settings.fixtures_dir, app.state.password_hasher, clock)
            app.state.database = database
            yield
        finally:
            database.dispose()

    app = FastAPI(title="TicketFlow", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.clock = clock
    app.state.password_hasher = PasswordHasher(settings.scrypt_n)
    app.state.email_sender = email_sender or InMemoryEmailSender(log_messages=settings.log_emails)

    app.add_exception_handler(DomainError, _handle_domain_error)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.include_router(api_auth.router)
    app.include_router(api_organizations.router)
    app.include_router(api_users.router)
    app.include_router(api_tickets.router)
    app.include_router(api_reports.router)
    app.include_router(web_auth.router)
    app.include_router(web_users.router)
    app.include_router(web_tickets.router)
    app.include_router(web_exports.router)
    app.mount("/app/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")
    return app


async def _handle_domain_error(request: Request, error: DomainError) -> Response:
    path = request.url.path
    if path == "/app" or path.startswith("/app/"):
        if isinstance(error, NotAuthenticated):
            return redirect("/app/login")
        return render(request, "error.html", error.status_code, errors=[error.message])
    headers = {"WWW-Authenticate": "Bearer"} if error.status_code == status.HTTP_401_UNAUTHORIZED else None
    return JSONResponse({"detail": error.message}, status_code=error.status_code, headers=headers)


async def _handle_validation_error(_request: Request, error: RequestValidationError) -> JSONResponse:
    # The default response echoes the input, which here can include passwords.
    detail = [{"loc": item["loc"], "msg": item["msg"], "type": item["type"]} for item in error.errors()]
    return JSONResponse({"detail": detail}, status_code=status.HTTP_422_UNPROCESSABLE_CONTENT)
