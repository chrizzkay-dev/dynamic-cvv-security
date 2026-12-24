"""JWT de acceso y refresco, y token CSRF ligado a la sesión."""

import hashlib
import hmac
import uuid
from datetime import timedelta
from typing import Literal

import jwt

from app.core.config import get_settings
from app.database.base import utcnow

ALGORITHM = "HS256"
ISSUER = "dynamic-cvv-security"
TokenType = Literal["access", "refresh"]


def create_token(kind: TokenType, user_id: uuid.UUID, session_id: uuid.UUID, jti: str) -> str:
    settings = get_settings()
    lifetime = (
        timedelta(minutes=settings.access_token_minutes)
        if kind == "access"
        else timedelta(days=settings.refresh_token_days)
    )
    now = utcnow()
    claims = {
        "iss": ISSUER,
        "typ": kind,
        "sub": str(user_id),
        "sid": str(session_id),
        "jti": jti,
        "iat": now,
        "exp": now + lifetime,
    }
    return jwt.encode(claims, settings.jwt_secret.get_secret_value(), algorithm=ALGORITHM)


def decode_token(token: str, kind: TokenType) -> dict | None:
    try:
        claims = jwt.decode(
            token,
            get_settings().jwt_secret.get_secret_value(),
            algorithms=[ALGORITHM],
            issuer=ISSUER,
            options={"require": ["exp", "iat", "sub", "sid", "jti", "typ"]},
        )
    except jwt.PyJWTError:
        return None
    return claims if claims["typ"] == kind else None


def hash_jti(jti: str) -> str:
    return hashlib.sha256(jti.encode()).hexdigest()


def csrf_token(session_id: str) -> str:
    key = get_settings().jwt_secret.get_secret_value().encode()
    return hmac.new(key, f"csrf:{session_id}".encode(), hashlib.sha256).hexdigest()


def csrf_matches(session_id: str, candidate: str | None) -> bool:
    return hmac.compare_digest(csrf_token(session_id).encode(), (candidate or "").encode())
