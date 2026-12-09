"""Registration, sessions and password recovery."""

import hmac
import uuid
from datetime import timedelta

from sqlalchemy.orm import Session

from ticketflow.clock import Clock
from ticketflow.config import Settings
from ticketflow.errors import EmailAlreadyRegistered, InvalidCredentials, InvalidResetCode, NotAuthenticated
from ticketflow.models import AuditAction, AuthSession, PasswordResetCode, Role, User
from ticketflow.repositories.auth_sessions import AuthSessionRepository
from ticketflow.repositories.password_reset_codes import PasswordResetCodeRepository
from ticketflow.repositories.users import UserRepository
from ticketflow.schemas.auth import LoginRequest, PasswordResetRequest, RegisterRequest, TokenResponse
from ticketflow.security import (
    PasswordHasher,
    decode_access_token,
    encode_access_token,
    generate_reset_code,
    hash_reset_code,
)
from ticketflow.services.audit import AuditRecorder
from ticketflow.services.email import EmailMessage, EmailSender


class AuthService:
    def __init__(
        self,
        session: Session,
        settings: Settings,
        clock: Clock,
        hasher: PasswordHasher,
        email_sender: EmailSender,
    ) -> None:
        self._session = session
        self._settings = settings
        self._secret_key = settings.secret_key.get_secret_value()
        self._clock = clock
        self._hasher = hasher
        self._email_sender = email_sender
        self._users = UserRepository(session)
        self._auth_sessions = AuthSessionRepository(session)
        self._reset_codes = PasswordResetCodeRepository(session)
        self._audit = AuditRecorder(session, clock)

    def register(self, data: RegisterRequest) -> User:
        if self._users.get_by_email(data.email) is not None:
            raise EmailAlreadyRegistered
        user = User(
            email=data.email,
            full_name=data.full_name,
            password_hash=self._hasher.hash(data.password),
            role=Role.CLIENT,
            organization=None,
            created_at=self._clock.now(),
        )
        self._users.add(user)
        self._session.flush()
        self._record(AuditAction.REGISTERED, user)
        self._session.commit()
        return user

    def login(self, data: LoginRequest) -> TokenResponse:
        user = self._users.get_by_email(data.email)
        password_hash = user.password_hash if user else self._hasher.dummy_hash
        if not self._hasher.verify(data.password, password_hash) or user is None or not user.can_sign_in:
            self._audit.record(
                AuditAction.LOGIN_FAILED,
                None,
                actor_email=data.email,
                organization_id=user.organization_id if user else None,
                entity_type="user",
                entity_id=user.id if user else None,
            )
            self._session.commit()
            raise InvalidCredentials

        now = self._clock.now()
        lifetime = timedelta(minutes=self._settings.access_token_ttl_minutes)
        auth_session = AuthSession(id=uuid.uuid4().hex, user_id=user.id, created_at=now, expires_at=now + lifetime)
        self._auth_sessions.add(auth_session)
        self._record(AuditAction.LOGIN, user)
        self._session.commit()
        token = encode_access_token(self._secret_key, user.id, auth_session.id, now, auth_session.expires_at)
        return TokenResponse(access_token=token, expires_in=int(lifetime.total_seconds()))

    def authenticate(self, token: str) -> tuple[User, AuthSession]:
        now = self._clock.now()
        session_id = decode_access_token(self._secret_key, token, now)
        auth_session = self._auth_sessions.get(session_id) if session_id else None
        if auth_session is None or auth_session.revoked_at is not None or auth_session.expires_at <= now:
            raise NotAuthenticated
        user = self._users.get(auth_session.user_id)
        if user is None or not user.can_sign_in:
            raise NotAuthenticated
        return user, auth_session

    def logout(self, user: User, auth_session: AuthSession) -> None:
        auth_session.revoked_at = self._clock.now()
        self._record(AuditAction.LOGOUT, user)
        self._session.commit()

    def request_password_reset(self, email: str) -> None:
        """Send a code if the account exists. Callers must not reveal whether it does."""
        user = self._users.get_by_email(email)
        if user is None or not user.can_sign_in:
            return
        now = self._clock.now()
        ttl = self._settings.reset_code_ttl_minutes
        code = generate_reset_code()
        self._reset_codes.invalidate_all_for_user(user.id, now)
        self._reset_codes.add(
            PasswordResetCode(
                user_id=user.id,
                code_hash=hash_reset_code(self._secret_key, code),
                created_at=now,
                expires_at=now + timedelta(minutes=ttl),
            )
        )
        self._record(AuditAction.PASSWORD_RESET_REQUESTED, user)
        self._session.commit()
        self._email_sender.send(
            EmailMessage(
                to=user.email,
                subject="TicketFlow: código para restablecer tu contraseña",
                body=(
                    f"Tu código de recuperación es: {code}\n"
                    f"Caduca en {ttl} minutos y solo puede usarse una vez.\n"
                    "Si no lo has pedido, ignora este mensaje."
                ),
            )
        )

    def reset_password(self, data: PasswordResetRequest) -> None:
        now = self._clock.now()
        user = self._users.get_by_email(data.email)
        code = self._reset_codes.get_unused_for_user(user.id) if user else None
        if (
            user is None
            or not user.can_sign_in
            or code is None
            or code.expires_at <= now
            or code.attempts >= self._settings.reset_code_max_attempts
        ):
            raise InvalidResetCode
        if not hmac.compare_digest(code.code_hash, hash_reset_code(self._secret_key, data.code)):
            code.attempts += 1
            self._session.commit()
            raise InvalidResetCode
        if not self._reset_codes.consume(code.id, now):
            raise InvalidResetCode
        user.password_hash = self._hasher.hash(data.new_password)
        self._auth_sessions.revoke_all_for_user(user.id, now)
        self._record(AuditAction.PASSWORD_RESET, user)
        self._session.commit()

    def _record(self, action: AuditAction, user: User) -> None:
        """An action of a user on their own account."""
        self._audit.record(
            action, user, organization_id=user.organization_id, entity_type="user", entity_id=user.id
        )
