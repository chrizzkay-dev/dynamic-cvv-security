import secrets
import uuid

from fastapi import APIRouter, status
from sqlalchemy import select

from app.api.deps import CurrentUser, Db, owned_card
from app.models import SimulatedCard
from app.schemas.cards import CardCreate, CardResponse, CardUpdate
from app.services.events import record_event

router = APIRouter(prefix="/api/cards", tags=["Tarjetas ficticias"])


@router.get("", response_model=list[CardResponse])
def list_cards(user: CurrentUser, db: Db):
    return db.scalars(
        select(SimulatedCard)
        .where(SimulatedCard.owner_id == user.id)
        .order_by(SimulatedCard.created_at.desc())
    ).all()


@router.post("", response_model=CardResponse, status_code=status.HTTP_201_CREATED)
def create_card(body: CardCreate, user: CurrentUser, db: Db):
    """Crea una tarjeta ficticia. El identificador lo genera el servidor y no es un PAN."""
    raw = secrets.token_hex(6).upper()
    card = SimulatedCard(
        owner_id=user.id,
        alias=body.alias,
        network=body.network,
        expiration_date=body.expiration_date,
        test_identifier=f"SIM-VISA-{raw[:4]}-{raw[4:8]}-{raw[8:]}",
    )
    db.add(card)
    record_event(db, "card_created", "success", user_id=user.id, card_alias=card.alias)
    db.commit()
    return card


@router.get("/{card_id}", response_model=CardResponse)
def get_card(card_id: uuid.UUID, user: CurrentUser, db: Db):
    return owned_card(db, user, card_id)


@router.patch("/{card_id}", response_model=CardResponse)
def update_card(card_id: uuid.UUID, body: CardUpdate, user: CurrentUser, db: Db):
    card = owned_card(db, user, card_id)
    changes = {
        k: v for k, v in body.model_dump(exclude_none=True).items() if getattr(card, k) != v
    }
    if changes:
        for field, value in changes.items():
            setattr(card, field, value)
        record_event(
            db, "card_updated", "success", user_id=user.id, card_alias=card.alias,
            detail=",".join(f"status_{v}" if k == "status" else k for k, v in changes.items()),
        )
        db.commit()
    return card


@router.delete("/{card_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_card(card_id: uuid.UUID, user: CurrentUser, db: Db):
    """Elimina la tarjeta y sus códigos. Los eventos del historial se conservan."""
    card = owned_card(db, user, card_id)
    record_event(db, "card_deleted", "success", user_id=user.id, card_alias=card.alias)
    db.delete(card)
    db.commit()
