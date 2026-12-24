import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, Db
from app.core.errors import not_found
from app.models import SecurityEvent
from app.schemas.system import EventPage, EventResponse
from app.services import reporting, simulator

router = APIRouter(prefix="/api/history", tags=["Historial"])

Page = Annotated[int, Query(ge=1, le=100_000)]
PageSize = Annotated[int, Query(ge=1, le=100)]
EventType = Annotated[str | None, Query(max_length=40, pattern=r"^[a-z_]+$")]
EventStatus = Literal["success", "rejected", "info"] | None


@router.get("", response_model=EventPage)
def list_history(
    user: CurrentUser, db: Db, page: Page = 1, page_size: PageSize = 20,
    event_type: EventType = None, status: EventStatus = None,
):
    """Eventos propios. Nunca incluyen valores de códigos."""
    simulator.expire_stale_codes(db, user.id)
    rows, total = reporting.paginate(
        db, reporting.event_query(user.id, event_type, status), page, page_size
    )
    return EventPage(items=[row[0] for row in rows], total=total, page=page, page_size=page_size)


@router.get("/{event_id}", response_model=EventResponse)
def get_event(event_id: uuid.UUID, user: CurrentUser, db: Db):
    event = db.get(SecurityEvent, event_id)
    if not event or event.user_id != user.id:
        raise not_found("Evento")
    return event
