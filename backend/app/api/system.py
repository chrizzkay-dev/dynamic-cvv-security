from fastapi import APIRouter, Response
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.deps import AdminUser, CurrentUser, Db
from app.core.config import get_settings
from app.integrations.registry import describe_providers
from app.schemas.system import (
    DashboardResponse,
    EnvironmentResponse,
    HealthResponse,
    SimulationSettings,
)
from app.services import reporting, simulator
from app.services.events import record_event
from app.services.system_settings import load_settings, save_settings

router = APIRouter(prefix="/api", tags=["Sistema"])
BANNER = "SIMULACIÓN — NO UTILIZAR PARA COMPRAS REALES"


def _environment() -> EnvironmentResponse:
    sandbox = get_settings().visa_provider == "sandbox"
    return EnvironmentResponse(
        operating_mode="visa_sandbox" if sandbox else "simulation",
        banner=BANNER,
        providers=[vars(p) for p in describe_providers()],
    )


@router.get("/health", response_model=HealthResponse)
def health(db: Db, response: Response):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        response.status_code = 503
        return HealthResponse(status="degraded", database="error")
    return HealthResponse(status="ok", database="ok")


@router.get("/system/environment", response_model=EnvironmentResponse)
def environment():
    return _environment()


@router.get("/system/settings", response_model=SimulationSettings)
def read_settings(_: CurrentUser, db: Db):
    return load_settings(db)


@router.put("/system/settings", response_model=SimulationSettings)
def update_settings(body: SimulationSettings, admin: AdminUser, db: Db):
    save_settings(db, body)
    record_event(db, "settings_updated", "success", user_id=admin.id)
    db.commit()
    return body


@router.get("/dashboard", response_model=DashboardResponse)
def dashboard(user: CurrentUser, db: Db):
    simulator.expire_stale_codes(db, user.id)
    rows, _ = reporting.paginate(db, reporting.event_query(user.id), 1, 6)
    return DashboardResponse(
        stats=reporting.usage_stats(db, user.id),
        recent_events=[row[0] for row in rows],
        environment=_environment(),
    )
