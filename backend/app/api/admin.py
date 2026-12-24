import uuid

from fastapi import APIRouter
from sqlalchemy import func, select

from app.api.deps import AdminUser, Db
from app.api.history import EventStatus, EventType, Page, PageSize
from app.core.errors import AppError, not_found
from app.models import User
from app.schemas.auth import UserResponse
from app.schemas.system import (
    AdminEventPage,
    AdminEventResponse,
    AdminOverview,
    EventResponse,
    UserStatusUpdate,
)
from app.services import reporting, simulator
from app.services.auth import revoke_user_sessions
from app.services.events import record_event

router = APIRouter(prefix="/api/admin", tags=["Administración"])


@router.get("/overview", response_model=AdminOverview)
def overview(_: AdminUser, db: Db):
    simulator.expire_stale_codes(db)

    def count(*conditions) -> int:
        return db.scalar(select(func.count(User.id)).where(*conditions)) or 0

    return AdminOverview(
        users_total=count(),
        users_active=count(User.status == "active"),
        users_with_mfa=count(User.mfa_enabled_at.is_not(None)),
        stats=reporting.usage_stats(db),
    )


@router.get("/security-events", response_model=AdminEventPage)
def security_events(
    _: AdminUser, db: Db, page: Page = 1, page_size: PageSize = 20,
    event_type: EventType = None, status: EventStatus = None,
):
    rows, total = reporting.paginate(
        db, reporting.event_query(None, event_type, status), page, page_size
    )
    items = [
        AdminEventResponse(
            **EventResponse.model_validate(event).model_dump(),
            user_id=event.user_id,
            username=username,
        )
        for event, username in rows
    ]
    return AdminEventPage(items=items, total=total, page=page, page_size=page_size)


@router.get("/users", response_model=list[UserResponse])
def list_users(_: AdminUser, db: Db):
    return db.scalars(select(User).order_by(User.created_at).limit(500)).all()


@router.patch("/users/{user_id}", response_model=UserResponse)
def update_user(user_id: uuid.UUID, body: UserStatusUpdate, admin: AdminUser, db: Db):
    """Activa o desactiva una cuenta. Al desactivarla se cierran sus sesiones."""
    user = db.get(User, user_id)
    if not user:
        raise not_found("Usuario")
    if user.id == admin.id:
        raise AppError(409, "self_update", "No puede cambiar el estado de su propia cuenta.")
    if user.status != body.status:
        user.status = body.status
        if body.status == "disabled":
            revoke_user_sessions(db, user.id)
        record_event(
            db, "user_status_changed", "success", user_id=admin.id,
            detail=f"{user.username}:{body.status}",
        )
        db.commit()
    return user
