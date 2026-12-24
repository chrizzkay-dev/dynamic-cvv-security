"""Registro de auditoría. Nunca recibe códigos, contraseñas ni tokens."""

import uuid
from typing import Literal

from sqlalchemy.orm import Session

from app.core.logging import log, request_id_var
from app.models import SecurityEvent

EventStatus = Literal["success", "rejected", "info"]
SIMULATION = "simulation"


def record_event(
    db: Session,
    event_type: str,
    status: EventStatus,
    *,
    user_id: uuid.UUID | None,
    card_alias: str | None = None,
    detail: str | None = None,
    environment: str = SIMULATION,
) -> SecurityEvent:
    """Añade el evento a la transacción en curso; quien llama hace commit."""
    event = SecurityEvent(
        user_id=user_id,
        card_alias=card_alias,
        event_type=event_type,
        event_status=status,
        detail=detail,
        request_id=request_id_var.get(),
        environment=environment,
    )
    db.add(event)
    log("security_event", event_type=event_type, status=status, detail=detail, env=environment)
    return event
