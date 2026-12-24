from collections.abc import Callable

from fastapi import APIRouter
from sqlalchemy.orm import Session

from app.api.deps import AdminUser, Db
from app.core.config import get_settings
from app.core.errors import AppError
from app.integrations.registry import configured_visa_provider, require_visa_provider
from app.integrations.visa_adapter import (
    AUTHENTICATE_UNAVAILABLE,
    OPERATIONS,
    VisaDcvv2Provider,
    VisaResult,
    missing_configuration,
)
from app.models import User
from app.schemas.visa import (
    VisaCapability,
    VisaGenerateRequest,
    VisaOperationResponse,
    VisaRequest,
    VisaStatusResponse,
)
from app.security.rate_limit import limiter
from app.services.events import record_event

router = APIRouter(prefix="/api/visa", tags=["Visa (Sandbox)"])


def _run(
    db: Session, admin: User, requested: str, operation: str,
    call: Callable[[VisaDcvv2Provider], VisaResult],
) -> VisaOperationResponse:
    limiter.check(f"visa:{admin.id}", get_settings().rate_limit_visa)
    provider = require_visa_provider(requested)
    environment = f"visa_{provider.environment}"
    try:
        result = call(provider)
    except AppError as exc:
        record_event(
            db, f"visa_{operation}", "rejected", user_id=admin.id,
            detail=exc.code, environment=environment,
        )
        db.commit()
        raise
    record_event(
        db, f"visa_{operation}", "success", user_id=admin.id,
        detail=None, environment=environment,
    )
    db.commit()
    is_mock = provider.environment == "mock"
    return VisaOperationResponse(
        provider=provider.name,
        environment=provider.environment,
        operation=operation,
        visa_authorized=not is_mock,
        transaction_id=result.transaction_id,
        action_code=result.action_code,
        items_returned=result.items_returned,
        enrolled=result.enrolled,
        notice="RESPUESTA FICTICIA: no hubo comunicación con Visa."
        if is_mock
        else "Respuesta de Visa Developer Sandbox. No es válida para compras reales.",
    )


@router.get("/status", response_model=VisaStatusResponse)
def visa_status(_: AdminUser):
    settings = get_settings()
    provider = configured_visa_provider(settings)
    capabilities = [
        VisaCapability(operation=name, supported=True, detail=f"POST {spec.path}")
        for name, spec in OPERATIONS.items()
    ]
    capabilities.append(
        VisaCapability(operation="authenticate", supported=False, detail=AUTHENTICATE_UNAVAILABLE)
    )
    return VisaStatusResponse(
        provider=provider.name if provider else "disabled",
        status=provider.describe().status if provider else "disabled",
        environment=provider.environment if provider else "none",
        missing_configuration=missing_configuration(settings)
        if settings.visa_provider == "sandbox"
        else [],
        capabilities=capabilities,
    )


@router.post("/generate", response_model=VisaOperationResponse)
def visa_generate(body: VisaGenerateRequest, admin: AdminUser, db: Db):
    """dCVV2 Generate. Los códigos devueltos por Visa no se exponen ni se guardan."""
    return _run(db, admin, body.provider, "generate", lambda p: p.generate(body.item_count))


@router.post("/enroll", response_model=VisaOperationResponse)
def visa_enroll(body: VisaRequest, admin: AdminUser, db: Db):
    return _run(db, admin, body.provider, "enroll", lambda p: p.enroll())


@router.post("/unenroll", response_model=VisaOperationResponse)
def visa_unenroll(body: VisaRequest, admin: AdminUser, db: Db):
    return _run(db, admin, body.provider, "unenroll", lambda p: p.unenroll())


@router.post("/inquiry", response_model=VisaOperationResponse)
def visa_inquiry(body: VisaRequest, admin: AdminUser, db: Db):
    return _run(db, admin, body.provider, "inquiry", lambda p: p.inquire())
