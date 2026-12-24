import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import APIKeyCookie, APIKeyHeader
from sqlalchemy.orm import Session

from app.core.errors import AppError, not_found
from app.database.base import utcnow
from app.database.session import get_db
from app.models import AuthSession, SimulatedCard, User
from app.security.tokens import csrf_matches, decode_token

ACCESS_COOKIE = "dcvv_access"
REFRESH_COOKIE = "dcvv_refresh"
CSRF_COOKIE = "dcvv_csrf"

Db = Annotated[Session, Depends(get_db)]
_access_cookie = APIKeyCookie(name=ACCESS_COOKIE, auto_error=False, description="Sesión (HttpOnly)")
csrf_header = APIKeyHeader(
    name="X-CSRF-Token", auto_error=False,
    description="Valor csrf_token devuelto por /api/auth/login. Obligatorio en POST, PATCH, PUT y DELETE.",
)


@dataclass(frozen=True)
class CurrentSession:
    user: User
    session_id: uuid.UUID


def get_current_session(
    request: Request,
    db: Db,
    access: Annotated[str | None, Depends(_access_cookie)],
    csrf: Annotated[str | None, Depends(csrf_header)],
) -> CurrentSession:
    claims = decode_token(access, "access") if access else None
    if not claims:
        raise AppError(401, "not_authenticated", "Inicie sesión para continuar.")
    session = db.get(AuthSession, uuid.UUID(claims["sid"]))
    user = db.get(User, uuid.UUID(claims["sub"]))
    if (
        not session or session.revoked_at or session.expires_at <= utcnow()
        or not user or user.status != "active"
    ):
        raise AppError(401, "not_authenticated", "Inicie sesión para continuar.")
    if request.method not in ("GET", "HEAD", "OPTIONS") and not csrf_matches(claims["sid"], csrf):
        raise AppError(403, "csrf_failed", "La solicitud no superó la verificación CSRF.")
    return CurrentSession(user, session.id)


Current = Annotated[CurrentSession, Depends(get_current_session)]


def get_current_user(current: Current) -> User:
    return current.user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(user: CurrentUser) -> User:
    if user.role != "admin":
        raise AppError(403, "forbidden", "Esta acción requiere el rol de administrador.")
    return user


AdminUser = Annotated[User, Depends(require_admin)]


def owned_card(db: Session, user: User, card_id: uuid.UUID) -> SimulatedCard:
    """404 también para tarjetas ajenas, para no revelar que existen."""
    card = db.get(SimulatedCard, card_id)
    if not card or card.owner_id != user.id:
        raise not_found("Tarjeta ficticia")
    return card
