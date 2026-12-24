"""Configuración central. Todo secreto llega por variables de entorno."""

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]
VISA_SANDBOX_URL = "https://sandbox.api.visa.com"
# Las pruebas no leen .env: así nunca usan credenciales reales ni llaman a Visa.
ENV_FILE = None if os.environ.get("APP_ENV") == "test" else ROOT_DIR / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE, extra="ignore", env_ignore_empty=True, hide_input_in_errors=True
    )

    app_env: Literal["development", "test", "production"] = "development"
    database_url: str

    jwt_secret: SecretStr = Field(min_length=32)
    code_pepper: SecretStr = Field(min_length=32)
    data_encryption_secret: SecretStr = Field(min_length=32)

    access_token_minutes: int = Field(default=15, ge=1, le=60)
    refresh_token_days: int = Field(default=7, ge=1, le=30)
    cookie_secure: bool = False
    allowed_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Peticiones por ventana de 60 s
    rate_limit_login_identity: int = Field(default=10, ge=1)
    rate_limit_auth_ip: int = Field(default=60, ge=1)
    rate_limit_generate: int = Field(default=20, ge=1)
    rate_limit_validate: int = Field(default=30, ge=1)
    rate_limit_visa: int = Field(default=10, ge=1)

    visa_provider: Literal["disabled", "mock", "sandbox"] = "disabled"
    # Solo existe "sandbox": producción requiere un proyecto autorizado aparte.
    visa_environment: Literal["sandbox"] = "sandbox"
    visa_base_url: str = VISA_SANDBOX_URL
    visa_user_id: str | None = None
    visa_password: SecretStr | None = None
    visa_certificate_path: Path | None = None
    visa_private_key_path: Path | None = None
    visa_ca_path: Path | None = None
    # Message Level Encryption: el portal la marca como obligatoria para dCVV2.
    visa_mle_key_id: str | None = None
    visa_mle_server_certificate_path: Path | None = None
    visa_mle_private_key_path: Path | None = None
    visa_client_id: str | None = None
    visa_agent_id: str | None = None
    visa_sandbox_test_pan: SecretStr | None = None
    visa_sandbox_test_pan_expiry: SecretStr | None = None
    # Visa publica otros datos de prueba para inscribir y consultar. Si faltan, se usan los de arriba.
    visa_management_client_id: str | None = None
    visa_management_test_pan: SecretStr | None = None
    visa_timeout_seconds: float = Field(default=10, gt=0, le=60)

    @field_validator("visa_base_url")
    @classmethod
    def only_visa_sandbox(cls, value: str) -> str:
        value = value.rstrip("/")
        if value != VISA_SANDBOX_URL:
            raise ValueError(f"VISA_BASE_URL solo admite {VISA_SANDBOX_URL}")
        return value

    @model_validator(mode="after")
    def check_security(self) -> "Settings":
        secrets = {
            s.get_secret_value()
            for s in (self.jwt_secret, self.code_pepper, self.data_encryption_secret)
        }
        if len(secrets) != 3:
            raise ValueError("JWT_SECRET, CODE_PEPPER y DATA_ENCRYPTION_SECRET deben ser distintos")
        if self.app_env == "production" and not self.cookie_secure:
            raise ValueError("COOKIE_SECURE debe ser true en producción")
        if "*" in self.allowed_origins:
            raise ValueError("ALLOWED_ORIGINS no admite comodines")
        return self

    @property
    def origins(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
