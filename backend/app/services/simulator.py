"""Motor de simulación local.

Los códigos son números aleatorios de `secrets`, sin relación alguna con el
algoritmo criptográfico dCVV2 de Visa ni con tarjetas reales. Este módulo no
importa nada de `app.integrations`.
"""

import hashlib
import hmac
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.database.base import utcnow
from app.models import SimulatedCard, SimulatedCode
from app.services.events import record_event

CODE_LENGTH = 3


class ValidationResult(StrEnum):
    VALID = "valid"
    INCORRECT = "incorrect_code"
    EXPIRED = "expired_code"
    ALREADY_USED = "already_used"
    INVALIDATED = "invalidated_code"
    LOCKED = "code_locked"
    CARD_DISABLED = "card_disabled"
    CARD_EXPIRED = "card_expired"
    NO_CODE = "no_code"


_RESULT_BY_STATUS = {
    "consumed": ValidationResult.ALREADY_USED,
    "expired": ValidationResult.EXPIRED,
    "invalidated": ValidationResult.INVALIDATED,
    "locked": ValidationResult.LOCKED,
}


@dataclass(frozen=True)
class GeneratedCode:
    record: SimulatedCode
    plaintext: str  # Se muestra una sola vez; nunca se guarda ni se registra.


def hash_code(code_id: uuid.UUID, code: str) -> str:
    """HMAC con clave externa: un SHA simple de 3 dígitos se invertiría al instante."""
    pepper = get_settings().code_pepper.get_secret_value().encode()
    return hmac.new(pepper, f"{code_id}:{code}".encode(), hashlib.sha256).hexdigest()


def card_is_expired(card: SimulatedCard, now: datetime) -> bool:
    return card.expiration_date < now.date()


def _transition(db: Session, code_id: uuid.UUID, to: str, *conditions, **values) -> bool:
    """Cambio de estado atómico: solo una transacción puede sacar un código de 'active'."""
    result = db.execute(
        update(SimulatedCode)
        .where(SimulatedCode.id == code_id, SimulatedCode.status == "active", *conditions)
        .values(status=to, **values)
        .execution_options(synchronize_session=False)
    )
    return result.rowcount == 1


def expire_stale_codes(db: Session, owner_id: uuid.UUID | None = None) -> int:
    """Marca los códigos vencidos y registra un evento por cada uno."""
    now = utcnow()
    query = (
        select(SimulatedCode.id, SimulatedCard.alias, SimulatedCard.owner_id)
        .join(SimulatedCard)
        .where(SimulatedCode.status == "active", SimulatedCode.expires_at <= now)
    )
    if owner_id:
        query = query.where(SimulatedCard.owner_id == owner_id)
    count = 0
    for code_id, alias, user_id in db.execute(query).all():
        if _transition(db, code_id, "expired", SimulatedCode.expires_at <= now):
            record_event(db, "code_expired", "info", user_id=user_id, card_alias=alias)
            count += 1
    db.commit()
    return count


def generate_code(db: Session, card: SimulatedCard, ttl_hours: int) -> GeneratedCode:
    expire_stale_codes(db, card.owner_id)
    now = utcnow()
    # Serializa las generaciones simultáneas de una misma tarjeta (PostgreSQL).
    db.scalar(select(SimulatedCard.id).where(SimulatedCard.id == card.id).with_for_update())
    db.refresh(card)
    if card.status != "active" or card_is_expired(card, now):
        reason = "card_disabled" if card.status != "active" else "card_expired"
        record_event(
            db, "code_generated", "rejected",
            user_id=card.owner_id, card_alias=card.alias, detail=reason,
        )
        db.commit()
        text = "está desactivada" if reason == "card_disabled" else "está vencida"
        raise AppError(409, reason, f"La tarjeta ficticia {text}; no se puede generar un código.")

    superseded = db.execute(
        update(SimulatedCode)
        .where(SimulatedCode.simulated_card_id == card.id, SimulatedCode.status == "active")
        .values(status="invalidated")
        .execution_options(synchronize_session=False)
    ).rowcount
    if superseded:
        record_event(
            db, "code_invalidated", "info",
            user_id=card.owner_id, card_alias=card.alias, detail="superseded",
        )

    code_id = uuid.uuid4()
    plaintext = "".join(secrets.choice("0123456789") for _ in range(CODE_LENGTH))
    record = SimulatedCode(
        id=code_id,
        simulated_card_id=card.id,
        code_hash=hash_code(code_id, plaintext),
        created_at=now,
        expires_at=now + timedelta(hours=ttl_hours),
    )
    db.add(record)
    record_event(
        db, "code_generated", "success",
        user_id=card.owner_id, card_alias=card.alias, detail=f"ttl_{ttl_hours}h",
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(
            409, "generation_conflict", "Otra solicitud generó un código a la vez. Reintente."
        ) from exc
    return GeneratedCode(record, plaintext)


def latest_code(db: Session, card_id: uuid.UUID, *, lock: bool = False) -> SimulatedCode | None:
    query = (
        select(SimulatedCode)
        .where(SimulatedCode.simulated_card_id == card_id)
        .order_by(SimulatedCode.created_at.desc())
        .limit(1)
        .execution_options(populate_existing=True)
    )
    return db.scalar(query.with_for_update() if lock else query)


def _evaluate(
    db: Session, card: SimulatedCard, code: str, max_failed_attempts: int
) -> ValidationResult:
    now = utcnow()
    if card.status != "active":
        return ValidationResult.CARD_DISABLED
    if card_is_expired(card, now):
        return ValidationResult.CARD_EXPIRED
    record = latest_code(db, card.id, lock=True)
    if record is None:
        return ValidationResult.NO_CODE
    if record.status == "locked":
        # Sin comparar: no debe revelar si el código era correcto.
        return ValidationResult.LOCKED

    if not hmac.compare_digest(record.code_hash, hash_code(record.id, code)):
        if record.status == "active":
            db.execute(
                update(SimulatedCode)
                .where(SimulatedCode.id == record.id)
                .values(failed_attempts=SimulatedCode.failed_attempts + 1)
                .execution_options(synchronize_session=False)
            )
            if _transition(
                db, record.id, "locked", SimulatedCode.failed_attempts >= max_failed_attempts
            ):
                record_event(
                    db, "code_locked", "rejected", user_id=card.owner_id, card_alias=card.alias
                )
        return ValidationResult.INCORRECT

    if _transition(
        db, record.id, "consumed", SimulatedCode.expires_at > now, consumed_at=now
    ):
        return ValidationResult.VALID

    # No se pudo consumir: venció, o su estado ya no era 'active'.
    if _transition(db, record.id, "expired", SimulatedCode.expires_at <= now):
        record_event(db, "code_expired", "info", user_id=card.owner_id, card_alias=card.alias)
    db.refresh(record)
    return _RESULT_BY_STATUS[record.status]


def validate_code(
    db: Session, card: SimulatedCard, code: str, max_failed_attempts: int
) -> ValidationResult:
    """Valida y consume en una sola transacción."""
    result = _evaluate(db, card, code, max_failed_attempts)
    accepted = result is ValidationResult.VALID
    record_event(
        db, "code_validated", "success" if accepted else "rejected",
        user_id=card.owner_id, card_alias=card.alias, detail=result.value,
    )
    db.commit()
    return result


def _close_code(
    db: Session, card: SimulatedCard, record: SimulatedCode, status: str, event: str, **values
) -> SimulatedCode:
    if not _transition(db, record.id, status, **values):
        db.rollback()
        raise AppError(409, "code_not_active", "El código ya no está activo.")
    record_event(db, event, "info", user_id=card.owner_id, card_alias=card.alias, detail="manual")
    db.commit()
    db.refresh(record)
    return record


def invalidate_code(db: Session, card: SimulatedCard, record: SimulatedCode) -> SimulatedCode:
    return _close_code(db, card, record, "invalidated", "code_invalidated")


def force_expire_code(db: Session, card: SimulatedCard, record: SimulatedCode) -> SimulatedCode:
    """Adelanta el vencimiento, para probar el caso sin esperar una hora."""
    return _close_code(db, card, record, "expired", "code_expired", expires_at=utcnow())
