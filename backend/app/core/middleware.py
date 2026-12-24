"""Identificador de petición, comprobación de origen, límites y cabeceras seguras."""

import logging
import time
import uuid

from fastapi import Request
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.logging import log, request_id_var

MAX_BODY_BYTES = 16_384
DOCS_PATHS = ("/docs", "/redoc")
API_CSP = "default-src 'none'; frame-ancestors 'none'"
# Swagger UI carga sus recursos desde jsDelivr y usa un script en línea.
DOCS_CSP = (
    "default-src 'none'; connect-src 'self'; img-src 'self' data: https://fastapi.tiangolo.com; "
    "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; frame-ancestors 'none'"
)


def error_response(status: int, code: str, message: str, headers=None, **extra) -> JSONResponse:
    body = {"code": code, "message": message, "request_id": request_id_var.get(), **extra}
    return JSONResponse({"error": body}, status_code=status, headers=headers)


def _precheck(request: Request) -> JSONResponse | None:
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return None
    origin = request.headers.get("origin")
    if origin and origin not in get_settings().origins:
        return error_response(403, "origin_rejected", "Origen no permitido.")
    length = request.headers.get("content-length")
    if "transfer-encoding" in request.headers and length is None:
        return error_response(411, "length_required", "Se requiere Content-Length.")
    if length and (not length.isdigit() or int(length) > MAX_BODY_BYTES):
        return error_response(413, "body_too_large", "La solicitud es demasiado grande.")
    return None


async def security_middleware(request: Request, call_next):
    token = request_id_var.set(str(uuid.uuid4()))
    started = time.monotonic()
    try:
        response = _precheck(request)
        if response is None:
            try:
                response = await call_next(request)
            except Exception:  # Último recurso: no filtrar detalles internos.
                logging.getLogger("dcvv").exception("unhandled_error")
                response = error_response(500, "internal_error", "Ocurrió un error interno.")
        path = request.url.path
        headers = response.headers
        headers["X-Request-ID"] = request_id_var.get()
        headers["X-Content-Type-Options"] = "nosniff"
        headers["X-Frame-Options"] = "DENY"
        headers["Referrer-Policy"] = "no-referrer"
        headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), payment=()"
        headers["Content-Security-Policy"] = DOCS_CSP if path.startswith(DOCS_PATHS) else API_CSP
        headers["Cache-Control"] = "no-store"
        if get_settings().cookie_secure:
            headers["Strict-Transport-Security"] = "max-age=31536000"
        log(
            "request", method=request.method, path=path, status=response.status_code,
            elapsed_ms=round((time.monotonic() - started) * 1000),
        )
        return response
    finally:
        request_id_var.reset(token)
