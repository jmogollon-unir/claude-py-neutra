"""Password hashing, access tokens, recovery codes and invitation tokens."""

import hashlib
import hmac
import secrets
from datetime import datetime

import jwt

SCRYPT_R = 8
SCRYPT_P = 5
JWT_ALGORITHM = "HS256"
# No 0/O or 1/I, so a code read from an email is not mistyped.
RESET_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
RESET_CODE_LENGTH = 8


class PasswordHasher:
    def __init__(self, n: int) -> None:
        self._n = n
        # Verified against when the email is unknown, so both cases take the same time.
        self.dummy_hash = self.hash(secrets.token_urlsafe(16))

    def hash(self, password: str) -> str:
        salt = secrets.token_bytes(16)
        digest = _scrypt(password, salt, self._n, SCRYPT_R, SCRYPT_P)
        return f"scrypt${self._n}${SCRYPT_R}${SCRYPT_P}${salt.hex()}${digest.hex()}"

    def verify(self, password: str, password_hash: str) -> bool:
        _, n, r, p, salt, digest = password_hash.split("$")
        candidate = _scrypt(password, bytes.fromhex(salt), int(n), int(r), int(p))
        return hmac.compare_digest(candidate, bytes.fromhex(digest))


def _scrypt(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p, maxmem=64 * 1024 * 1024)


def encode_access_token(
    secret_key: str, user_id: int, session_id: str, issued_at: datetime, expires_at: datetime
) -> str:
    claims = {"sub": str(user_id), "jti": session_id, "iat": issued_at, "exp": expires_at}
    return jwt.encode(claims, secret_key, algorithm=JWT_ALGORITHM)


def decode_access_token(secret_key: str, token: str, now: datetime) -> str | None:
    """Return the session id of a correctly signed, unexpired token, otherwise None."""
    try:
        claims = jwt.decode(
            token,
            secret_key,
            algorithms=[JWT_ALGORITHM],
            # Time claims are checked below against the application clock.
            options={"require": ["sub", "jti", "iat", "exp"], "verify_exp": False, "verify_iat": False},
        )
    except jwt.InvalidTokenError:
        return None
    if claims["exp"] <= now.timestamp():
        return None
    return claims["jti"]


def generate_invitation_token() -> str:
    return secrets.token_urlsafe(32)


def hash_invitation_token(secret_key: str, token: str) -> str:
    return hmac.new(secret_key.encode(), f"invitation:{token}".encode(), hashlib.sha256).hexdigest()


def generate_reset_code() -> str:
    return "".join(secrets.choice(RESET_CODE_ALPHABET) for _ in range(RESET_CODE_LENGTH))


def hash_reset_code(secret_key: str, code: str) -> str:
    normalized = code.replace(" ", "").replace("-", "").upper()
    return hmac.new(secret_key.encode(), normalized.encode(), hashlib.sha256).hexdigest()
