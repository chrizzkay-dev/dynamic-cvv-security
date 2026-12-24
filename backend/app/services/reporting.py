"""Consultas de solo lectura para panel, historial y administración."""

import uuid

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.models import SecurityEvent, SimulatedCard, SimulatedCode, User
from app.schemas.system import UsageStats


def usage_stats(db: Session, owner_id: uuid.UUID | None = None) -> UsageStats:
    cards = select(func.count(SimulatedCard.id))
    active = (
        select(func.count(SimulatedCode.id))
        .join(SimulatedCard)
        .where(SimulatedCode.status == "active")
    )
    # Los totales salen de los eventos: no bajan al eliminar una tarjeta.
    events = select(
        SecurityEvent.event_type, SecurityEvent.event_status, func.count(SecurityEvent.id)
    ).group_by(SecurityEvent.event_type, SecurityEvent.event_status)
    if owner_id:
        cards = cards.where(SimulatedCard.owner_id == owner_id)
        active = active.where(SimulatedCard.owner_id == owner_id)
        events = events.where(SecurityEvent.user_id == owner_id)
    counts = {(kind, status): n for kind, status, n in db.execute(events)}
    return UsageStats(
        total_cards=db.scalar(cards) or 0,
        codes_generated=counts.get(("code_generated", "success"), 0),
        codes_active=db.scalar(active) or 0,
        codes_accepted=counts.get(("code_validated", "success"), 0),
        codes_expired=counts.get(("code_expired", "info"), 0),
        validations_rejected=counts.get(("code_validated", "rejected"), 0),
    )


def event_query(
    user_id: uuid.UUID | None = None, event_type: str | None = None, status: str | None = None
) -> Select:
    query = select(SecurityEvent, User.username).outerjoin(User)
    if user_id:
        query = query.where(SecurityEvent.user_id == user_id)
    if event_type:
        query = query.where(SecurityEvent.event_type == event_type)
    if status:
        query = query.where(SecurityEvent.event_status == status)
    return query


def paginate(db: Session, query: Select, page: int, page_size: int) -> tuple[list, int]:
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0
    rows = db.execute(
        query.order_by(SecurityEvent.created_at.desc(), SecurityEvent.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return rows, total
