"""Helpers shared by the server-rendered pages."""

from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, Form, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, ValidationError

from ticketflow.models import Role, User
from ticketflow.roles import ROLE_LABELS
from ticketflow.routers.dependencies import AuthServiceDep
from ticketflow.routers.web.csrf import CSRF_COOKIE, csrf_token_for, verify_csrf

SESSION_COOKIE = "ticketflow_session"
FIELD_ERRORS = {
    "email": "Introduce un correo válido.",
    "full_name": "El nombre es obligatorio (máximo 120 caracteres).",
    "password": "La contraseña debe tener entre 8 y 128 caracteres.",
    "new_password": "La nueva contraseña debe tener entre 8 y 128 caracteres.",
    "code": "Introduce el código que has recibido.",
    "role": "Elige un rol válido.",
    "token": "La invitación no es válida o ha caducado. Pide que te envíen otra.",
}

templates = Jinja2Templates(directory=Path(__file__).resolve().parents[2] / "templates")
templates.env.globals.update(role_labels=ROLE_LABELS, Role=Role)

FormField = Annotated[str, Form()]
Protected = [Depends(verify_csrf)]


def get_web_user(request: Request, service: AuthServiceDep) -> User:
    """The user of the session cookie; NotAuthenticated ends up as a redirect to the login page."""
    return service.authenticate(request.cookies.get(SESSION_COOKIE, ""))[0]


WebUser = Annotated[User, Depends(get_web_user)]


def render(request: Request, name: str, status_code: int = 200, **context: Any) -> HTMLResponse:
    token = csrf_token_for(request)
    response = templates.TemplateResponse(
        request, name, {"csrf_token": token, **context}, status_code=status_code
    )
    response.headers["Cache-Control"] = "no-store"
    # Invitation links carry their token in the address.
    response.headers["Referrer-Policy"] = "no-referrer"
    response.set_cookie(CSRF_COOKIE, token, **cookie_options(request))
    return response


def cookie_options(request: Request) -> dict[str, Any]:
    secure = request.app.state.settings.cookie_secure
    return {"httponly": True, "samesite": "lax", "secure": secure, "path": "/app"}


def redirect(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=status.HTTP_303_SEE_OTHER)


def parse_form[T: BaseModel](model: type[T], **values: str) -> tuple[T | None, list[str]]:
    try:
        return model.model_validate(values), []
    except ValidationError as error:
        fields = dict.fromkeys(str(item["loc"][0]) for item in error.errors())
        return None, [FIELD_ERRORS[field] for field in fields]
