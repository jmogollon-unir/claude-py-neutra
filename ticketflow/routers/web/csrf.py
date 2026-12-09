"""CSRF protection for HTML forms (double-submit cookie)."""

import hmac
import secrets
from typing import Annotated

from fastapi import Form, HTTPException, Request, status

CSRF_COOKIE = "ticketflow_csrf"


def csrf_token_for(request: Request) -> str:
    return request.cookies.get(CSRF_COOKIE) or secrets.token_urlsafe(32)


def verify_csrf(request: Request, csrf_token: Annotated[str, Form()] = "") -> None:
    expected = request.cookies.get(CSRF_COOKIE, "")
    if not expected or not hmac.compare_digest(expected.encode(), csrf_token.encode()):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "El formulario ha caducado. Recarga la página e inténtalo de nuevo."
        )
