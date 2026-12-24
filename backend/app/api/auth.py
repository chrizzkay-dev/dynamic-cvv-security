from fastapi import APIRouter, Request, Response, status

from app.api.deps import ACCESS_COOKIE, CSRF_COOKIE, REFRESH_COOKIE, Current, CurrentUser, Db
from app.core.config import get_settings
from app.core.errors import AppError
from app.schemas.auth import (
    LoginRequest,
    MfaDisableRequest,
    MfaEnableRequest,
    MfaSetupResponse,
    PasswordChangeRequest,
    PasswordConfirmRequest,
    RegisterRequest,
    SessionResponse,
    UserResponse,
)
from app.security.rate_limit import limiter
from app.services import auth as service
from app.services.events import record_event
from app.services.system_settings import load_settings

router = APIRouter(prefix="/api/auth", tags=["Autenticación"])
REFRESH_PATH = "/api/auth/refresh"


def _set_cookies(response: Response, issued: service.IssuedSession) -> None:
    settings = get_settings()
    common = {"secure": settings.cookie_secure, "samesite": "strict"}
    lifetime = settings.refresh_token_days * 86400
    response.set_cookie(
        ACCESS_COOKIE, issued.access_token, httponly=True, path="/api",
        max_age=settings.access_token_minutes * 60, **common,
    )
    response.set_cookie(
        REFRESH_COOKIE, issued.refresh_token, httponly=True, path=REFRESH_PATH,
        max_age=lifetime, **common,
    )
    # Legible por el frontend a propósito: no autentica por sí sola.
    response.set_cookie(
        CSRF_COOKIE, issued.csrf_token, httponly=False, path="/", max_age=lifetime, **common
    )


def _clear_cookies(response: Response) -> None:
    options = {"secure": get_settings().cookie_secure, "samesite": "strict"}
    response.delete_cookie(ACCESS_COOKIE, path="/api", httponly=True, **options)
    response.delete_cookie(REFRESH_COOKIE, path=REFRESH_PATH, httponly=True, **options)
    response.delete_cookie(CSRF_COOKIE, path="/", **options)


def _limit_ip(request: Request) -> None:
    # No se confía en X-Forwarded-For: el cliente puede falsificarlo.
    ip = request.client.host if request.client else "?"
    limiter.check(f"auth-ip:{ip}", get_settings().rate_limit_auth_ip)


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, request: Request, db: Db):
    """Crea una cuenta con rol `user`. El rol no puede elegirse."""
    _limit_ip(request)
    if not load_settings(db).registration_enabled:
        raise AppError(403, "registration_disabled", "El registro de cuentas está desactivado.")
    return service.register_user(db, body.username, body.email, body.password)


@router.post("/login", response_model=SessionResponse)
def login(body: LoginRequest, request: Request, response: Response, db: Db):
    """Inicia sesión con usuario o correo. Si hay MFA, responde `mfa_required` hasta recibir `otp`."""
    _limit_ip(request)
    limiter.check(f"login:{body.identity}", get_settings().rate_limit_login_identity)
    user, issued = service.login(db, body.identity, body.password, body.otp)
    _set_cookies(response, issued)
    return SessionResponse(user=UserResponse.model_validate(user), csrf_token=issued.csrf_token)


@router.post("/refresh", status_code=status.HTTP_204_NO_CONTENT)
def refresh(request: Request, response: Response, db: Db):
    """Rota la sesión usando la cookie de refresco. Reutilizar un token antiguo la revoca."""
    _limit_ip(request)
    token = request.cookies.get(REFRESH_COOKIE)
    if not token:
        raise AppError(401, "session_expired", "La sesión venció. Inicie sesión de nuevo.")
    _set_cookies(response, service.refresh(db, token))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(current: Current, response: Response, db: Db):
    service.revoke_session(db, current.session_id)
    record_event(db, "logout", "success", user_id=current.user.id)
    db.commit()
    _clear_cookies(response)


@router.get("/me", response_model=UserResponse)
def me(user: CurrentUser):
    return user


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(body: PasswordChangeRequest, current: Current, db: Db):
    """Cambia la contraseña y cierra las demás sesiones."""
    limiter.check(f"reauth:{current.user.id}", get_settings().rate_limit_login_identity)
    service.change_password(
        db, current.user, current.session_id, body.current_password, body.new_password
    )


@router.post("/mfa/setup", response_model=MfaSetupResponse)
def mfa_setup(body: PasswordConfirmRequest, user: CurrentUser, db: Db):
    limiter.check(f"reauth:{user.id}", get_settings().rate_limit_login_identity)
    secret, uri = service.start_mfa(db, user, body.password)
    return MfaSetupResponse(secret=secret, provisioning_uri=uri)


@router.post("/mfa/enable", status_code=status.HTTP_204_NO_CONTENT)
def mfa_enable(body: MfaEnableRequest, user: CurrentUser, db: Db):
    limiter.check(f"reauth:{user.id}", get_settings().rate_limit_login_identity)
    service.enable_mfa(db, user, body.otp)


@router.post("/mfa/disable", status_code=status.HTTP_204_NO_CONTENT)
def mfa_disable(body: MfaDisableRequest, user: CurrentUser, db: Db):
    limiter.check(f"reauth:{user.id}", get_settings().rate_limit_login_identity)
    service.disable_mfa(db, user, body.password, body.otp)
