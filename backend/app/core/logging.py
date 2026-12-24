"""Logs JSON estructurados con redacción de datos sensibles."""

import json
import logging
import re
from contextvars import ContextVar
from datetime import UTC, datetime

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")

SENSITIVE_KEYS = re.compile(
    r"pass|secret|token|authorization|cookie|otp|cvv|pan$|panexpdt|^code$|pepper", re.IGNORECASE
)
# Secuencias de 12 a 19 dígitos (con separadores opcionales): posible PAN.
PAN_PATTERN = re.compile(r"(?<!\d)\d(?:[ -]?\d){11,18}(?!\d)")
REDACTED = "[REDACTADO]"


def redact(value, key: str = ""):
    if key and SENSITIVE_KEYS.search(key):
        return REDACTED
    if isinstance(value, dict):
        return {k: redact(v, str(k)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact(v) for v in value]
    if isinstance(value, bool) or value is None:
        return value
    text = str(value)
    clean = PAN_PATTERN.sub(REDACTED, text)
    return value if clean == text and isinstance(value, (int, float, str)) else clean


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "ts": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "request_id": request_id_var.get(),
            "message": redact(record.getMessage()),
        }
        entry.update(redact(getattr(record, "data", {})))
        if record.exc_info and record.exc_info[0]:
            # Solo el tipo: el texto de la excepción puede contener datos de la petición.
            entry["exception"] = record.exc_info[0].__name__
            tb = record.exc_info[2]
            while tb and tb.tb_next:
                tb = tb.tb_next
            if tb:
                entry["at"] = f"{tb.tb_frame.f_code.co_filename}:{tb.tb_lineno}"
        return json.dumps(entry, ensure_ascii=False, default=str)


def configure_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logger = logging.getLogger("dcvv")
    logger.handlers = [handler]
    logger.setLevel(logging.INFO)
    logger.propagate = False


def log(message: str, level: int = logging.INFO, **data) -> None:
    logging.getLogger("dcvv").log(level, message, extra={"data": data})
