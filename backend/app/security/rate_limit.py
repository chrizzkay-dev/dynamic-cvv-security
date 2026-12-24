"""Límite de peticiones por ventana deslizante, en memoria del proceso.

Con varios procesos o réplicas haría falta un almacén compartido (p. ej. Redis).
"""

import time
from collections import deque
from threading import Lock

from app.core.errors import AppError

WINDOW_SECONDS = 60
_MAX_KEYS = 10_000


class RateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = {}
        self._lock = Lock()

    def check(self, key: str, limit: int) -> None:
        now = time.monotonic()
        with self._lock:
            if len(self._hits) >= _MAX_KEYS:
                self._hits = {
                    k: v for k, v in self._hits.items() if v and v[-1] > now - WINDOW_SECONDS
                }
            hits = self._hits.setdefault(key, deque())
            while hits and hits[0] <= now - WINDOW_SECONDS:
                hits.popleft()
            if len(hits) >= limit:
                retry = int(WINDOW_SECONDS - (now - hits[0])) + 1
                raise AppError(
                    429,
                    "rate_limited",
                    f"Demasiadas solicitudes. Intente de nuevo en {retry} segundos.",
                    {"Retry-After": str(retry)},
                )
            hits.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = RateLimiter()
