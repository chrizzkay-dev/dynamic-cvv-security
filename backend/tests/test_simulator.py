import ast
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from threading import Barrier
from uuid import UUID

import pytest

from app.database.base import utcnow
from app.database.session import get_session_factory
from app.models import SecurityEvent, SimulatedCard, SimulatedCode
from app.services import simulator
from tests.conftest import wrong


@pytest.fixture
def card(user):
    return user.new_card()


def test_generate_is_labelled_and_hashed(user, card, db):
    data = user.generate(card["id"], ttl_hours=6)
    assert len(data["code"]) == 3 and data["code"].isdigit()
    assert data["simulated"] is True and data["label"].startswith("SIMULADO")
    assert data["provider"] == "local_simulation"
    lifetime = datetime.fromisoformat(data["expires_at"]) - datetime.fromisoformat(
        data["created_at"]
    )
    assert lifetime == timedelta(hours=6)
    record = db.get(SimulatedCode, UUID(data["id"]))
    assert len(record.code_hash) == 64 and record.code_hash != data["code"]
    assert "code" not in user.get(f"/api/cvv/status/{data['id']}").json()


@pytest.mark.parametrize("ttl", [1, 2, 6, 12, 18])
def test_allowed_ttls(user, card, ttl):
    user.generate(card["id"], ttl_hours=ttl)


@pytest.mark.parametrize("ttl", [0, 3, 24, -1, "x"])
def test_rejected_ttls(user, card, ttl):
    r = user.post("/api/cvv/generate", json={"card_id": card["id"], "ttl_hours": ttl})
    assert r.status_code == 422


def test_valid_then_reused(user, card):
    code = user.generate(card["id"])
    assert user.validate(card["id"], code["code"]) == "valid"
    assert user.validate(card["id"], code["code"]) == "already_used"
    status = user.get(f"/api/cvv/status/{code['id']}").json()
    assert status["status"] == "consumed" and status["consumed_at"]


def test_incorrect_does_not_consume(user, card):
    code = user.generate(card["id"])["code"]
    assert user.validate(card["id"], wrong(code)) == "incorrect_code"
    assert user.validate(card["id"], code) == "valid"


def test_natural_expiry(user, card, db, monkeypatch):
    code = user.generate(card["id"], ttl_hours=1)
    monkeypatch.setattr(simulator, "utcnow", lambda: utcnow() + timedelta(minutes=59))
    assert user.get(f"/api/cvv/status/{code['id']}").json()["status"] == "active"
    monkeypatch.setattr(simulator, "utcnow", lambda: utcnow() + timedelta(hours=1, seconds=1))
    assert user.validate(card["id"], code["code"]) == "expired_code"
    assert user.validate(card["id"], code["code"]) == "expired_code"
    assert db.query(SecurityEvent).filter_by(event_type="code_expired").count() == 1


def test_expiry_sweep(user, card, db, monkeypatch):
    user.generate(card["id"])
    monkeypatch.setattr(simulator, "utcnow", lambda: utcnow() + timedelta(hours=2))
    assert simulator.expire_stale_codes(db) == 1
    assert simulator.expire_stale_codes(db) == 0
    stats = user.get("/api/dashboard").json()["stats"]
    assert (stats["codes_expired"], stats["codes_active"]) == (1, 0)


def test_forced_expiry_and_invalidation(user, card):
    code = user.generate(card["id"])
    r = user.post("/api/cvv/expire", json={"code_id": code["id"]})
    assert r.json()["status"] == "expired"
    assert user.validate(card["id"], code["code"]) == "expired_code"

    code = user.generate(card["id"])
    r = user.post("/api/cvv/invalidate", json={"code_id": code["id"]})
    assert r.json()["status"] == "invalidated"
    assert user.validate(card["id"], code["code"]) == "invalidated_code"
    r = user.post("/api/cvv/invalidate", json={"code_id": code["id"]})
    assert r.status_code == 409


def test_new_code_supersedes_previous(user, card):
    first = user.generate(card["id"])
    second = user.generate(card["id"])
    assert user.get(f"/api/cvv/status/{first['id']}").json()["status"] == "invalidated"
    if first["code"] != second["code"]:
        assert user.validate(card["id"], first["code"]) == "incorrect_code"


def test_disabled_and_expired_card(user, card, db):
    code = user.generate(card["id"])["code"]
    path = f"/api/cards/{card['id']}"
    user.patch(path, json={"status": "disabled"})
    assert user.validate(card["id"], code) == "card_disabled"
    r = user.post("/api/cvv/generate", json={"card_id": card["id"]})
    assert r.status_code == 409 and r.json()["error"]["code"] == "card_disabled"
    user.patch(path, json={"status": "active"})
    db.get(SimulatedCard, UUID(card["id"])).expiration_date = utcnow().date() - timedelta(days=1)
    db.commit()
    assert user.validate(card["id"], code) == "card_expired"


def test_no_code(user, card):
    assert user.validate(card["id"], "123") == "no_code"


@pytest.mark.parametrize("code", ["", "12", "1234", "abc", "１２３", "1 2", None])
def test_malformed_code(user, card, code):
    r = user.post("/api/cvv/validate", json={"card_id": card["id"], "code": code})
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_request"


def test_lock_after_failed_attempts(user, card):
    code = user.generate(card["id"])["code"]
    for _ in range(5):
        assert user.validate(card["id"], wrong(code)) == "incorrect_code"
    assert user.validate(card["id"], code) == "code_locked"


def _parallel(card_id: str, codes: list[str]) -> Counter:
    barrier = Barrier(len(codes))

    def attempt(code: str) -> str:
        with get_session_factory()() as session:
            card = session.get(SimulatedCard, UUID(card_id))
            session.commit()
            barrier.wait()
            return simulator.validate_code(session, card, code, 5).value

    with ThreadPoolExecutor(len(codes)) as pool:
        return Counter(pool.map(attempt, codes))


def test_concurrent_validation_consumes_once(user, card):
    for _ in range(5):
        code = user.generate(card["id"])["code"]
        assert _parallel(card["id"], [code] * 8) == {"valid": 1, "already_used": 7}


def test_concurrent_failures_are_all_counted(user, card, db):
    data = user.generate(card["id"])
    _parallel(card["id"], [wrong(data["code"])] * 8)
    assert db.get(SimulatedCode, UUID(data["id"])).status == "locked"


def test_concurrent_generation_leaves_one_active(user, card, db):
    barrier = Barrier(6)

    def attempt(_):
        with get_session_factory()() as session:
            target = session.get(SimulatedCard, UUID(card["id"]))
            session.commit()
            barrier.wait()
            simulator.generate_code(session, target, 1)

    with ThreadPoolExecutor(6) as pool:
        futures = [pool.submit(attempt, i) for i in range(6)]
        errors = [f.exception() for f in futures if f.exception()]
    assert all(getattr(e, "code", "") == "generation_conflict" for e in errors), errors
    assert db.query(SimulatedCode).filter_by(status="active").count() == 1


def test_rate_limits(user, card, settings):
    settings(rate_limit_generate=2, rate_limit_validate=2)
    body = {"card_id": card["id"]}
    codes = [user.post("/api/cvv/generate", json=body).status_code for _ in range(3)]
    assert codes == [201, 201, 429]
    body["code"] = "000"
    codes = [user.post("/api/cvv/validate", json=body).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_simulator_is_independent_of_visa():
    tree = ast.parse(Path(simulator.__file__).read_text(encoding="utf-8"))
    modules = [n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
    modules += [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
    assert "app.models" in modules
    assert not any("integrations" in m or "visa" in m.lower() for m in modules)
