"""Server-rendered authentication pages."""

from fastapi import APIRouter, Request, status

from ticketflow.errors import DomainError, NotAuthenticated
from ticketflow.routers.dependencies import AuthServiceDep
from ticketflow.routers.web.common import (
    SESSION_COOKIE,
    FormField,
    Protected,
    WebUser,
    cookie_options,
    parse_form,
    redirect,
    render,
)
from ticketflow.schemas.auth import LoginRequest, PasswordRecoveryRequest, PasswordResetRequest, RegisterRequest

router = APIRouter(prefix="/app", include_in_schema=False)


@router.get("")
def home(request: Request, user: WebUser):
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
def login_page(request: Request, registered: bool = False, reset: bool = False, activated: bool = False):
    notice = None
    if registered:
        notice = "Cuenta creada. Ya puedes iniciar sesión."
    elif reset:
        notice = "Contraseña actualizada. Inicia sesión con la nueva."
    elif activated:
        notice = "Invitación aceptada. Ya puedes iniciar sesión."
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
                SESSION_COOKIE, token.access_token, max_age=token.expires_in, **cookie_options(request)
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
    response.delete_cookie(SESSION_COOKIE, **cookie_options(request))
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
