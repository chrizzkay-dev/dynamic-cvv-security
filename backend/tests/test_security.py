import json
import logging
import sys

import pytest
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.core.logging import JsonFormatter, redact
from app.main import app
from app.services import simulator
from tests.conftest import PASSWORD


def test_security_headers(anon):
    r = anon.get("/api/health")
    assert r.json() == {"status": "ok", "database": "ok"}
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"
    assert r.headers["Cache-Control"] == "no-store"
    assert "default-src 'none'" in r.headers["Content-Security-Policy"]
    assert anon.get("/docs").status_code == 200


def test_cors_only_allows_known_origins(anon):
    def allowed(origin):
        headers = {"Origin": origin, "Access-Control-Request-Method": "POST"}
        return anon.options("/api/cards", headers=headers).headers.get(
            "access-control-allow-origin"
        )

    assert allowed("http://localhost:3000") == "http://localhost:3000"
    assert allowed("https://malo.example") is None


@pytest.mark.parametrize("payload", ["' OR '1'='1", "'; DROP TABLE users;--", 'x" OR 1=1 --'])
def test_sql_injection_attempts(user, anon, payload):
    r = anon.post("/api/auth/login", json={"identity": payload, "password": payload})
    assert r.status_code == 401
    assert user.new_card(payload)["alias"] == payload
    assert user.get("/api/history", params={"event_type": payload}).status_code == 422
    assert user.get("/api/auth/me").status_code == 200


def test_unhandled_errors_are_generic(user, monkeypatch):
    card = user.new_card()

    def boom(*_args):
        raise RuntimeError("detalle interno secreto")

    monkeypatch.setattr(simulator, "generate_code", boom)
    r = user.post("/api/cvv/generate", json={"card_id": card["id"]})
    assert r.status_code == 500 and "secreto" not in r.text
    assert r.json()["error"]["request_id"] == r.headers["X-Request-ID"]
    assert r.headers["X-Content-Type-Options"] == "nosniff"


def test_validation_errors_do_not_echo_password(anon):
    r = anon.post("/api/auth/register", json={"username": "a", "email": "b", "password": "corta9"})
    assert r.status_code == 422 and "corta9" not in r.text


def test_body_size_limit(anon):
    r = anon.post("/api/auth/login", content=b"x" * 20_000)
    assert r.status_code == 413


def test_codes_and_passwords_never_reach_logs(user, capsys):
    logger = logging.getLogger("dcvv")
    lines = []
    handler = logging.Handler()
    handler.setFormatter(JsonFormatter())
    handler.emit = lambda record: lines.append(json.loads(handler.format(record)))
    logger.addHandler(handler)
    try:
        card = user.new_card()
        code = user.generate(card["id"])["code"]
        user.validate(card["id"], code)
        user.login("ana")
    finally:
        logger.removeHandler(handler)
    assert len(lines) > 5
    for line in lines:
        assert PASSWORD not in json.dumps(line)
        assert code not in [str(v) for k, v in line.items() if k not in ("status", "elapsed_ms")]


def test_redaction():
    clean = redact({"password": "a", "nested": {"pan": 1}, "msg": "n 4111 1111 1111 1111 fin"})
    assert clean["password"] == clean["nested"]["pan"] == "[REDACTADO]"
    assert "4111" not in clean["msg"]
    try:
        raise ValueError("4111111111111111")
    except ValueError:
        record = logging.LogRecord("dcvv", 40, "f", 1, "m", None, sys.exc_info())
    assert "4111" not in JsonFormatter().format(record)


def test_insecure_configuration_is_refused():
    values = get_settings().model_dump()
    for bad in (
        {"app_env": "production", "cookie_secure": False},
        {"jwt_secret": "corto"},
        {"jwt_secret": "p" * 48},
        {"allowed_origins": "*"},
    ):
        with pytest.raises(ValidationError):
            Settings(**values | bad)


def test_every_route_except_public_ones_requires_authentication(anon):
    public = {
        ("post", "/api/auth/register"), ("post", "/api/auth/login"),
        ("post", "/api/auth/refresh"), ("get", "/api/health"),
        ("get", "/api/system/environment"),
    }
    checked = 0
    for path, operations in app.openapi()["paths"].items():
        for method in operations:
            if (method, path) in public:
                continue
            url = path
            for name in ("card_id", "code_id", "event_id", "user_id"):
                url = url.replace(f"{{{name}}}", "00000000-0000-0000-0000-000000000000")
            assert anon.request(method, url).status_code == 401, (method, path)
            checked += 1
    assert checked > 20
