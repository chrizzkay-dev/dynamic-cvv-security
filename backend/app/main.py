from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException

from app.api import admin, auth, cards, cvv, history, system, visa
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.logging import configure_logging
from app.core.middleware import error_response, security_middleware

DESCRIPTION = """
**SIMULACIÓN — NO UTILIZAR PARA COMPRAS REALES.** Prototipo educativo de CVV dinámico
que trabaja solo con datos ficticios.

Para probar desde Swagger: ejecute `POST /api/auth/login`, copie `csrf_token`
y péguelo en **Authorize → X-CSRF-Token**.
"""

HTTP_MESSAGES = {
    404: ("not_found", "La ruta no existe."),
    405: ("method_not_allowed", "Método no permitido."),
}


async def handle_app_error(_: Request, exc: AppError):
    return error_response(exc.status_code, exc.code, exc.message, exc.headers)


async def handle_validation_error(_: Request, exc: RequestValidationError):
    # Solo el nombre del campo y el motivo: nunca se devuelve el valor recibido.
    fields = []
    for error in exc.errors():
        location = [str(part) for part in error["loc"] if part not in ("body", "query", "path")]
        if error["type"] == "value_error" and "ctx" in error:
            reason = str(error["ctx"].get("error", "Valor no válido."))
            if location[-1:] == ["email"]:
                reason = "Correo no válido."
        elif error["type"] == "extra_forbidden":
            reason, location = "Campo no permitido.", location[:-1]
        elif error["type"] == "missing":
            reason = "Campo obligatorio."
        else:
            reason = "Valor no válido."
        fields.append({"field": ".".join(location), "reason": reason})
    return error_response(422, "invalid_request", "La solicitud no es válida.", fields=fields)


async def handle_http_error(_: Request, exc: HTTPException):
    code, message = HTTP_MESSAGES.get(exc.status_code, ("http_error", "Solicitud rechazada."))
    return error_response(exc.status_code, code, message, exc.headers)


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging()
    production = settings.app_env == "production"
    app = FastAPI(
        title="Dynamic CVV Security App",
        version="1.0.0",
        description=DESCRIPTION,
        docs_url=None if production else "/docs",
        redoc_url=None,
        openapi_url=None if production else "/openapi.json",
    )
    app.add_exception_handler(AppError, handle_app_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(HTTPException, handle_http_error)
    for module in (auth, cards, cvv, history, admin, system, visa):
        app.include_router(module.router)
    app.middleware("http")(security_middleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
        allow_headers=["Content-Type", "X-CSRF-Token"],
    )
    return app


app = create_app()
