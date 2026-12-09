"""Application settings, read from environment variables."""

import os
import secrets
from collections.abc import Mapping
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

ENV_PREFIX = "TICKETFLOW_"
DEFAULT_FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True)

    # A random key is safe here: the database is in memory, so tokens do not outlive the process anyway.
    secret_key: SecretStr = Field(default_factory=lambda: SecretStr(secrets.token_urlsafe(48)))
    access_token_ttl_minutes: int = Field(default=60, ge=1)
    reset_code_ttl_minutes: int = Field(default=15, ge=1)
    reset_code_max_attempts: int = Field(default=5, ge=1)
    invitation_ttl_hours: int = Field(default=72, ge=1)
    # Base of the links sent by email. Never taken from the request, whose Host header can be forged.
    public_base_url: str = Field(default="http://127.0.0.1:8000", pattern=r"^https?://[^\s?#]+$")
    export_max_rows: int = Field(default=5000, ge=1)
    fixtures_dir: Path = DEFAULT_FIXTURES_DIR
    load_fixtures: bool = True
    cookie_secure: bool = False
    log_emails: bool = False
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    scrypt_n: int = Field(default=2**14, ge=2)

    @field_validator("secret_key")
    @classmethod
    def _secret_key_is_long_enough(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < 32:
            raise ValueError("TICKETFLOW_SECRET_KEY must have at least 32 characters")
        return value

    @field_validator("scrypt_n")
    @classmethod
    def _scrypt_n_is_power_of_two(cls, value: int) -> int:
        if value & (value - 1):
            raise ValueError("TICKETFLOW_SCRYPT_N must be a power of two")
        return value

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> "Settings":
        environ = os.environ if environ is None else environ
        values = {
            name: environ[ENV_PREFIX + name.upper()]
            for name in cls.model_fields
            if environ.get(ENV_PREFIX + name.upper())
        }
        return cls.model_validate(values)
