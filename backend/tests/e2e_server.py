"""Backend aislado para Playwright: base temporal propia y puerto 8100."""

import os
import secrets
import sys
import tempfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
os.chdir(BACKEND)
folder = tempfile.mkdtemp(prefix="dcvv-e2e-")
os.environ.update(
    APP_ENV="test",
    DATABASE_URL=f"sqlite:///{(Path(folder) / 'e2e.db').as_posix()}",
    JWT_SECRET=secrets.token_hex(32),
    CODE_PEPPER=secrets.token_hex(32),
    DATA_ENCRYPTION_SECRET=secrets.token_hex(32),
    ALLOWED_ORIGINS="http://localhost:3100",
    COOKIE_SECURE="false",
    VISA_PROVIDER="mock",
    RATE_LIMIT_AUTH_IP="500",
    RATE_LIMIT_LOGIN_IDENTITY="100",
)

import uvicorn  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402

from app.database.session import get_session_factory  # noqa: E402
from app.main import app  # noqa: E402
from app.services.auth import register_user  # noqa: E402

if __name__ == "__main__":
    command.upgrade(Config("alembic.ini"), "head")
    with get_session_factory()() as db:
        register_user(db, "admin_e2e", "admin@example.com", "clave-larga-de-prueba").role = "admin"
        db.commit()
    uvicorn.run(app, host="127.0.0.1", port=8100, access_log=False, log_level="warning")
