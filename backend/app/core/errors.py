"""Errores de dominio con mensajes seguros para el usuario."""


class AppError(Exception):
    def __init__(self, status_code: int, code: str, message: str, headers: dict | None = None):
        super().__init__(code)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.headers = headers or {}


def not_found(what: str = "Recurso") -> AppError:
    return AppError(404, "not_found", f"{what}: no se encontró.")
