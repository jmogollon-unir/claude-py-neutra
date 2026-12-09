"""Server-rendered authentication pages."""

from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Form, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, ValidationError

from ticketflow.errors import DomainError, NotAuthenticated
from ticketflow.routers.dependencies import AuthServiceDep
from ticketflow.routers.web.csrf import CSRF_COOKIE, csrf_token_for, verify_csrf
from ticketflow.schemas.auth import LoginRequest, PasswordRecoveryRequest, PasswordResetRequest, RegisterRequest

SESSION_COOKIE = "ticketflow_session"
FIELD_ERRORS = {
    "email": "Introduce un correo válido.",
    "full_name": "El nombre es obligatorio (máximo 120 caracteres).",
    "password": "La contraseña debe tener entre 8 y 128 caracteres.",
    "new_password": "La nueva contraseña debe tener entre 8 y 128 caracteres.",
    "code": "Introduce el código que has recibido.",
}

router = APIRouter(prefix="/app", include_in_schema=False)
templates = Jinja2Templates(directory=Path(__file__).resolve().parents[2] / "templates")

FormField = Annotated[str, Form()]
Protected = [Depends(verify_csrf)]


def render(request: Request, name: str, status_code: int = 200, **context: Any) -> HTMLResponse:
    token = csrf_token_for(request)
    response = templates.TemplateResponse(
        request, name, {"csrf_token": token, **context}, status_code=status_code
    )
    response.headers["Cache-Control"] = "no-store"
    response.set_cookie(CSRF_COOKIE, token, **_cookie_options(request))
    return response


def _cookie_options(request: Request) -> dict[str, Any]:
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


@router.get("")
def home(request: Request, service: AuthServiceDep):
    try:
        user, _ = service.authenticate(request.cookies.get(SESSION_COOKIE, ""))
    except NotAuthenticated:
        return redirect("/app/login")
    return render(request, "home.html", user=user)


@router.get("/register")
def register_page(request: Request):
    return render(request, "register.html")


@router.post("/register", dependencies=Protected)
def register(
    request: Request,
    service: AuthServiceDep,
    email: FormField = "",
    full_name: FormField = "",
    password: FormField = "",
):
    data, errors = parse_form(RegisterRequest, email=email, full_name=full_name, password=password)
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    if data is not None:
        try:
            service.register(data)
            return redirect("/app/login?registered=1")
        except DomainError as error:
            errors, status_code = [error.message], error.status_code
    return render(request, "register.html", status_code, errors=errors, email=email, full_name=full_name)


@router.get("/login")
def login_page(request: Request, registered: bool = False, reset: bool = False):
    notice = None
    if registered:
        notice = "Cuenta creada. Ya puedes iniciar sesión."
    elif reset:
        notice = "Contraseña actualizada. Inicia sesión con la nueva."
    return render(request, "login.html", notice=notice)


@router.post("/login", dependencies=Protected)
def login(request: Request, service: AuthServiceDep, email: FormField = "", password: FormField = ""):
    data, errors = parse_form(LoginRequest, email=email, password=password)
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    if data is not None:
        try:
            token = service.login(data)
        except DomainError as error:
            errors, status_code = [error.message], error.status_code
        else:
            response = redirect("/app")
            response.set_cookie(
                SESSION_COOKIE, token.access_token, max_age=token.expires_in, **_cookie_options(request)
            )
            return response
    return render(request, "login.html", status_code, errors=errors, email=email)


@router.post("/logout", dependencies=Protected)
def logout(request: Request, service: AuthServiceDep):
    try:
        _, auth_session = service.authenticate(request.cookies.get(SESSION_COOKIE, ""))
        service.logout(auth_session)
    except NotAuthenticated:
        pass  # An expired session still has to have its cookie removed.
    response = redirect("/app/login")
    response.delete_cookie(SESSION_COOKIE, **_cookie_options(request))
    return response


@router.get("/recover")
def recover_page(request: Request):
    return render(request, "recover.html")


@router.post("/recover", dependencies=Protected)
def recover(request: Request, service: AuthServiceDep, email: FormField = ""):
    data, errors = parse_form(PasswordRecoveryRequest, email=email)
    if data is None:
        return render(request, "recover.html", status.HTTP_422_UNPROCESSABLE_CONTENT, errors=errors, email=email)
    service.request_password_reset(data.email)
    return redirect("/app/recover/confirm?sent=1")


@router.get("/recover/confirm")
def reset_page(request: Request, sent: bool = False):
    notice = "Si existe una cuenta con ese correo, recibirás un código de recuperación." if sent else None
    return render(request, "reset.html", notice=notice)


@router.post("/recover/confirm", dependencies=Protected)
def reset(
    request: Request,
    service: AuthServiceDep,
    email: FormField = "",
    code: FormField = "",
    new_password: FormField = "",
):
    data, errors = parse_form(PasswordResetRequest, email=email, code=code, new_password=new_password)
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    if data is not None:
        try:
            service.reset_password(data)
            return redirect("/app/login?reset=1")
        except DomainError as error:
            errors, status_code = [error.message], error.status_code
    return render(request, "reset.html", status_code, errors=errors, email=email, code=code)
