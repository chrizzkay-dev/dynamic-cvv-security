import secrets
import uuid
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.database.base import utcnow
from app.models import AuthSession, User
from app.security import passwords, tokens, totp
from app.services.events import record_event


@dataclass(frozen=True)
class IssuedSession:
    access_token: str
    refresh_token: str
    csrf_token: str


def _issue(user_id: uuid.UUID, session_id: uuid.UUID, jti: str) -> IssuedSession:
    return IssuedSession(
        tokens.create_token("access", user_id, session_id, secrets.token_urlsafe(16)),
        tokens.create_token("refresh", user_id, session_id, jti),
        tokens.csrf_token(str(session_id)),
    )


def register_user(db: Session, username: str, email: str, password: str) -> User:
    user = User(username=username, email=email, password_hash=passwords.hash_password(password))
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(409, "user_exists", "El usuario o el correo ya están registrados.") from exc
    record_event(db, "user_registered", "success", user_id=user.id)
    db.commit()
    return user


def _consume_otp(db: Session, user: User, otp: str) -> bool:
    """Acepta un TOTP una única vez, incluso con peticiones simultáneas."""
    if not user.totp_secret_encrypted:
        return False
    step = totp.matching_step(user.totp_secret_encrypted, otp, user.totp_last_step)
    if step is None:
        return False
    result = db.execute(
        update(User)
        .where(
            User.id == user.id, or_(User.totp_last_step.is_(None), User.totp_last_step < step)
        )
        .values(totp_last_step=step)
    )
    return result.rowcount == 1


def login(db: Session, identity: str, password: str, otp: str | None) -> tuple[User, IssuedSession]:
    user = db.scalar(select(User).where(or_(User.username == identity, User.email == identity)))
    password_ok = passwords.verify_password(password, user.password_hash if user else None)

    def reject(detail: str, code: str = "invalid_credentials",
               message: str = "Credenciales incorrectas.") -> AppError:
        record_event(db, "login", "rejected", user_id=user.id if user else None, detail=detail)
        db.commit()
        return AppError(401, code, message)

    if not user or not password_ok:
        raise reject("bad_credentials")
    if user.status != "active":
        raise reject("user_disabled")
    if user.mfa_enabled_at:
        if not otp:
            # Contraseña correcta: aún no es un rechazo, falta el segundo factor.
            raise AppError(401, "mfa_required", "Introduzca el código de su aplicación TOTP.")
        if not _consume_otp(db, user, otp):
            raise reject("bad_totp", "invalid_totp", "Código TOTP incorrecto o ya utilizado.")

    if passwords.needs_rehash(user.password_hash):
        user.password_hash = passwords.hash_password(password)
    session_id, jti = uuid.uuid4(), secrets.token_urlsafe(32)
    db.add(
        AuthSession(
            id=session_id,
            user_id=user.id,
            refresh_hash=tokens.hash_jti(jti),
            expires_at=utcnow() + timedelta(days=get_settings().refresh_token_days),
        )
    )
    record_event(db, "login", "success", user_id=user.id)
    db.commit()
    return user, _issue(user.id, session_id, jti)


def refresh(db: Session, refresh_token: str) -> IssuedSession:
    invalid = AppError(401, "session_expired", "La sesión venció. Inicie sesión de nuevo.")
    claims = tokens.decode_token(refresh_token, "refresh")
    if not claims:
        raise invalid
    user_id, session_id = uuid.UUID(claims["sub"]), uuid.UUID(claims["sid"])
    session = db.get(AuthSession, session_id)
    user = db.get(User, user_id)
    if not session or session.revoked_at or session.expires_at <= utcnow():
        raise invalid
    if not user or user.status != "active":
        raise invalid

    jti = secrets.token_urlsafe(32)
    rotated = db.execute(
        update(AuthSession)
        .where(
            AuthSession.id == session_id,
            AuthSession.revoked_at.is_(None),
            AuthSession.refresh_hash == tokens.hash_jti(claims["jti"]),
        )
        .values(
            refresh_hash=tokens.hash_jti(jti),
            expires_at=utcnow() + timedelta(days=get_settings().refresh_token_days),
        )
    )
    if rotated.rowcount != 1:
        # Un token de refresco ya rotado se está reutilizando: posible robo.
        revoke_session(db, session_id)
        record_event(db, "session_revoked", "rejected", user_id=user_id, detail="refresh_reuse")
        db.commit()
        raise invalid
    db.commit()
    return _issue(user_id, session_id, jti)


def revoke_session(db: Session, session_id: uuid.UUID) -> None:
    db.execute(
        update(AuthSession)
        .where(AuthSession.id == session_id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )


def revoke_user_sessions(
    db: Session, user_id: uuid.UUID, except_id: uuid.UUID | None = None
) -> None:
    query = update(AuthSession).where(
        AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None)
    )
    if except_id:
        query = query.where(AuthSession.id != except_id)
    db.execute(query.values(revoked_at=utcnow()))


def require_password(db: Session, user: User, password: str, action: str) -> None:
    if not passwords.verify_password(password, user.password_hash):
        record_event(db, action, "rejected", user_id=user.id, detail="bad_credentials")
        db.commit()
        raise AppError(403, "wrong_password", "La contraseña actual no es correcta.")


def change_password(
    db: Session, user: User, session_id: uuid.UUID, current: str, new: str
) -> None:
    require_password(db, user, current, "password_changed")
    user.password_hash = passwords.hash_password(new)
    revoke_user_sessions(db, user.id, except_id=session_id)
    record_event(db, "password_changed", "success", user_id=user.id)
    db.commit()


def start_mfa(db: Session, user: User, password: str) -> tuple[str, str]:
    if user.mfa_enabled_at:
        raise AppError(409, "mfa_already_enabled", "La verificación en dos pasos ya está activa.")
    require_password(db, user, password, "mfa_enabled")
    secret, encrypted = totp.new_secret()
    user.totp_secret_encrypted, user.totp_last_step = encrypted, None
    db.commit()
    return secret, totp.provisioning_uri(secret, user.email)


def enable_mfa(db: Session, user: User, otp: str) -> None:
    if user.mfa_enabled_at:
        raise AppError(409, "mfa_already_enabled", "La verificación en dos pasos ya está activa.")
    if not _consume_otp(db, user, otp):
        record_event(db, "mfa_enabled", "rejected", user_id=user.id, detail="bad_totp")
        db.commit()
        raise AppError(400, "invalid_totp", "Código TOTP incorrecto.")
    user.mfa_enabled_at = utcnow()
    record_event(db, "mfa_enabled", "success", user_id=user.id)
    db.commit()


def disable_mfa(db: Session, user: User, password: str, otp: str) -> None:
    if not user.mfa_enabled_at:
        raise AppError(409, "mfa_not_enabled", "La verificación en dos pasos no está activa.")
    require_password(db, user, password, "mfa_disabled")
    if not _consume_otp(db, user, otp):
        record_event(db, "mfa_disabled", "rejected", user_id=user.id, detail="bad_totp")
        db.commit()
        raise AppError(400, "invalid_totp", "Código TOTP incorrecto o ya utilizado.")
    user.mfa_enabled_at = user.totp_secret_encrypted = user.totp_last_step = None
    record_event(db, "mfa_disabled", "success", user_id=user.id)
    db.commit()
