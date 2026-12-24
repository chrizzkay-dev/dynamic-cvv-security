"""Cada ejecución usa una base propia creada con las migraciones reales.

Por defecto SQLite temporal; con TEST_DATABASE_URL se usa PostgreSQL. Esa base
se vacía en cada prueba, así que su nombre debe contener "test".
"""

import os
import tempfile
import uuid
from datetime import timedelta
from pathlib import Path

import pytest

_url = os.environ.get("TEST_DATABASE_URL")
if _url and "test" not in _url.rsplit("/", 1)[-1]:
    raise SystemExit("TEST_DATABASE_URL debe apuntar a una base cuyo nombre contenga 'test'.")
_tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)

os.environ.update(
    APP_ENV="test",
    DATABASE_URL=_url or f"sqlite:///{(Path(_tmp.name) / 'test.db').as_posix()}",
    JWT_SECRET="j" * 48,
    CODE_PEPPER="p" * 48,
    DATA_ENCRYPTION_SECRET="d" * 48,
    VISA_PROVIDER="mock",
    ALLOWED_ORIGINS="http://localhost:3000",
    COOKIE_SECURE="false",
)

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.database.base import Base, utcnow  # noqa: E402
from app.database.session import get_engine, get_session_factory  # noqa: E402
from app.main import app  # noqa: E402
from app.models import User  # noqa: E402
from app.security.rate_limit import limiter  # noqa: E402

PASSWORD = "clave-larga-de-prueba"


@pytest.fixture(scope="session", autouse=True)
def _schema():
    config = Config(str(Path(__file__).parents[1] / "alembic.ini"))
    command.upgrade(config, "head")
    yield
    command.downgrade(config, "base")
    get_engine().dispose()


@pytest.fixture(autouse=True)
def _clean():
    limiter.reset()
    yield
    with get_engine().begin() as connection:
        for table in reversed(Base.metadata.sorted_tables):
            connection.execute(table.delete())


@pytest.fixture
def settings(monkeypatch):
    """Permite ajustar la configuración durante una prueba."""
    current = get_settings()

    def change(**values):
        for name, value in values.items():
            monkeypatch.setattr(current, name, value)
        return current

    return change


@pytest.fixture
def db():
    with get_session_factory()() as session:
        yield session


class Api(TestClient):
    """Cliente con CSRF automático, como hace el frontend."""

    def register(self, name: str):
        return self.post(
            "/api/auth/register",
            json={"username": name, "email": f"{name}@example.com", "password": PASSWORD},
        )

    def login(self, name: str, **extra):
        response = self.post(
            "/api/auth/login", json={"identity": name, "password": PASSWORD, **extra}
        )
        if response.status_code == 200:
            self.headers["X-CSRF-Token"] = response.json()["csrf_token"]
        return response

    def new_card(self, alias: str = "Tarjeta demo") -> dict:
        expiry = (utcnow() + timedelta(days=700)).date().isoformat()
        response = self.post("/api/cards", json={"alias": alias, "expiration_date": expiry})
        assert response.status_code == 201, response.text
        return response.json()

    def generate(self, card_id: str, **extra) -> dict:
        response = self.post("/api/cvv/generate", json={"card_id": card_id, **extra})
        assert response.status_code == 201, response.text
        return response.json()

    def validate(self, card_id: str, code: str) -> str:
        response = self.post("/api/cvv/validate", json={"card_id": card_id, "code": code})
        assert response.status_code == 200, response.text
        return response.json()["result"]


def wrong(code: str) -> str:
    return f"{(int(code) + 1) % 1000:03d}"


@pytest.fixture
def anon():
    with Api(app, raise_server_exceptions=False) as client:
        yield client


@pytest.fixture
def make_user():
    clients = []

    def build(name: str | None = None, role: str = "user") -> Api:
        name = name or f"u{uuid.uuid4().hex[:8]}"
        client = Api(app, raise_server_exceptions=False)
        clients.append(client)
        assert client.register(name).status_code == 201
        if role != "user":
            with get_session_factory()() as session:
                session.query(User).filter_by(username=name).update({"role": role})
                session.commit()
        assert client.login(name).status_code == 200
        client.name = name
        return client

    yield build
    for client in clients:
        client.close()


@pytest.fixture
def user(make_user):
    return make_user("ana")


@pytest.fixture
def admin(make_user):
    return make_user("jefa", role="admin")
