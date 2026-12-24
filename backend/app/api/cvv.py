import uuid

from fastapi import APIRouter, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, Db, owned_card
from app.core.config import get_settings
from app.core.errors import not_found
from app.models import SimulatedCard, SimulatedCode, User
from app.schemas.cvv import (
    CodeRequest,
    CodeStatusResponse,
    GeneratedCodeResponse,
    GenerateRequest,
    ValidateRequest,
    ValidationResponse,
)
from app.security.rate_limit import limiter
from app.services import simulator
from app.services.simulator import ValidationResult
from app.services.system_settings import load_settings

router = APIRouter(prefix="/api/cvv", tags=["Simulación CVV"])

MESSAGES = {
    ValidationResult.VALID: "Código simulado válido. Quedó consumido y no puede reutilizarse.",
    ValidationResult.INCORRECT: "El código simulado es incorrecto.",
    ValidationResult.EXPIRED: "El código simulado venció.",
    ValidationResult.ALREADY_USED: "El código simulado ya fue utilizado.",
    ValidationResult.INVALIDATED: "El código simulado fue invalidado.",
    ValidationResult.LOCKED: "El código se bloqueó por demasiados intentos fallidos. Genere otro.",
    ValidationResult.CARD_DISABLED: "La tarjeta ficticia está desactivada.",
    ValidationResult.CARD_EXPIRED: "La tarjeta ficticia está vencida.",
    ValidationResult.NO_CODE: "La tarjeta ficticia no tiene ningún código generado.",
}


def _status_fields(record: SimulatedCode) -> dict:
    return {
        "id": record.id,
        "card_id": record.simulated_card_id,
        "status": record.status,
        "created_at": record.created_at,
        "expires_at": record.expires_at,
        "consumed_at": record.consumed_at,
    }


def _owned_code(
    db: Session, user: User, code_id: uuid.UUID
) -> tuple[SimulatedCard, SimulatedCode]:
    record = db.get(SimulatedCode, code_id)
    card = db.get(SimulatedCard, record.simulated_card_id) if record else None
    if not record or not card or card.owner_id != user.id:
        raise not_found("Código simulado")
    return card, record


@router.post(
    "/generate", response_model=GeneratedCodeResponse, status_code=status.HTTP_201_CREATED
)
def generate(body: GenerateRequest, user: CurrentUser, db: Db):
    """Genera un código SIMULADO aleatorio. Se devuelve una sola vez e invalida el anterior."""
    limiter.check(f"generate:{user.id}", get_settings().rate_limit_generate)
    card = owned_card(db, user, body.card_id)
    ttl = body.ttl_hours or load_settings(db).default_ttl_hours
    generated = simulator.generate_code(db, card, ttl)
    return GeneratedCodeResponse(code=generated.plaintext, **_status_fields(generated.record))


@router.post("/validate", response_model=ValidationResponse)
def validate(body: ValidateRequest, user: CurrentUser, db: Db):
    """Valida el último código de la tarjeta y lo consume de forma atómica."""
    limiter.check(f"validate:{user.id}", get_settings().rate_limit_validate)
    card = owned_card(db, user, body.card_id)
    result = simulator.validate_code(db, card, body.code, load_settings(db).max_failed_attempts)
    return ValidationResponse(
        accepted=result is ValidationResult.VALID, result=result.value, message=MESSAGES[result]
    )


@router.get("/status/{code_id}", response_model=CodeStatusResponse)
def code_status(code_id: uuid.UUID, user: CurrentUser, db: Db):
    _, record = _owned_code(db, user, code_id)
    simulator.expire_stale_codes(db, user.id)
    db.refresh(record)
    return CodeStatusResponse(**_status_fields(record))


@router.post("/invalidate", response_model=CodeStatusResponse)
def invalidate(body: CodeRequest, user: CurrentUser, db: Db):
    card, record = _owned_code(db, user, body.code_id)
    return CodeStatusResponse(**_status_fields(simulator.invalidate_code(db, card, record)))


@router.post("/expire", response_model=CodeStatusResponse)
def force_expire(body: CodeRequest, user: CurrentUser, db: Db):
    """Fuerza el vencimiento, para probar códigos expirados sin esperar."""
    card, record = _owned_code(db, user, body.code_id)
    return CodeStatusResponse(**_status_fields(simulator.force_expire_code(db, card, record)))
