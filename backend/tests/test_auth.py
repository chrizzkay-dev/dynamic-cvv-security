from datetime import timedelta

import pyotp
import pytest

from app.api.deps import ACCESS_COOKIE, REFRESH_COOKIE
from app.database.base import utcnow
from app.models import AuthSession, User
from app.security import tokens
from tests.conftest import PASSWORD


def test_register_login_me_logout(anon):
    created = anon.register("Ana")
    assert created.status_code == 201
    assert created.json()["username"] == "ana" and created.json()["role"] == "user"
    assert "password" not in created.text

    login = anon.login("ana@example.com")
    assert login.status_code == 200
    cookies = login.headers.get_list("set-cookie")
    for name in (ACCESS_COOKIE, REFRESH_COOKIE):
        cookie = next(c for c in cookies if c.startswith(name))
        assert "HttpOnly" in cookie and "samesite=strict" in cookie.lower()
    assert anon.get("/api/auth/me").json()["username"] == "ana"

    old_access = anon.cookies.get(ACCESS_COOKIE)
    assert anon.post("/api/auth/logout").status_code == 204
    anon.cookies.set(ACCESS_COOKIE, old_access)
    assert anon.get("/api/auth/me").status_code == 401  # revocada en el servidor


def test_password_is_argon2id(user, db):
    assert db.query(User).one().password_hash.startswith("$argon2id$")


@pytest.mark.parametrize(
    "change", [{"password": "corta"}, {"username": "a b"}, {"email": "x"}, {"role": "admin"}]
)
def test_register_rejects_bad_input(anon, change):
    body = {"username": "eva", "email": "eva@example.com", "password": PASSWORD} | change
    assert anon.post("/api/auth/register", json=body).status_code == 422


def test_duplicate_user(user, anon):
    assert anon.register("ana").status_code == 409


def test_wrong_and_unknown_credentials_look_the_same(user, anon):
    bodies = []
    for identity in ("ana", "nadie"):
        r = anon.post("/api/auth/login", json={"identity": identity, "password": "incorrecta-xx"})
        assert r.status_code == 401
        bodies.append((r.json()["error"]["code"], r.json()["error"]["message"]))
    assert bodies[0] == bodies[1]


def test_csrf_and_origin(user):
    assert user.post("/api/cards", json={}, headers={"X-CSRF-Token": "x"}).status_code == 403
    r = user.post("/api/auth/logout", headers={"Origin": "https://malo.example"})
    assert r.json()["error"]["code"] == "origin_rejected"
    assert user.get("/api/auth/me").status_code == 200


def test_expired_forged_and_wrong_type_tokens(user, anon, monkeypatch, db):
    session = db.query(AuthSession).one()
    refresh = tokens.create_token("refresh", session.user_id, session.id, "x")
    good = tokens.create_token("access", session.user_id, session.id, "x")
    monkeypatch.setattr(tokens, "utcnow", lambda: utcnow() - timedelta(hours=2))
    expired = tokens.create_token("access", session.user_id, session.id, "x")
    none_alg = "eyJhbGciOiJub25lIn0." + good.split(".")[1] + "."
    for token in (refresh, expired, good[:-3] + "abc", none_alg, "basura"):
        anon.cookies.clear()
        anon.cookies.set(ACCESS_COOKIE, token)
        assert anon.get("/api/auth/me").status_code == 401


def test_refresh_rotates_and_reuse_revokes(user):
    old = user.cookies.get(REFRESH_COOKIE)
    assert user.post("/api/auth/refresh").status_code == 204
    assert user.cookies.get(REFRESH_COOKIE) != old
    assert user.get("/api/auth/me").status_code == 200

    user.cookies.delete(REFRESH_COOKIE)
    user.cookies.set(REFRESH_COOKIE, old, path="/api/auth/refresh")
    assert user.post("/api/auth/refresh").status_code == 401
    assert user.get("/api/auth/me").status_code == 401  # toda la sesión quedó revocada


def test_mfa_flow(user, anon):
    assert user.post("/api/auth/mfa/setup", json={"password": "mala"}).status_code == 403
    setup = user.post("/api/auth/mfa/setup", json={"password": PASSWORD}).json()
    totp = pyotp.TOTP(setup["secret"])
    now = utcnow()
    assert anon.login("ana").status_code == 200  # todavía no está activa

    otp = totp.at(now)
    assert user.post("/api/auth/mfa/enable", json={"otp": otp}).status_code == 204
    assert user.get("/api/auth/me").json()["mfa_enabled"] is True
    assert anon.login("ana").json()["error"]["code"] == "mfa_required"
    assert anon.login("ana", otp=otp).json()["error"]["code"] == "invalid_totp"  # repetido
    following = totp.at(now + timedelta(seconds=30))
    assert anon.login("ana", otp=following).status_code == 200


def test_mfa_secret_is_encrypted(user, db):
    secret = user.post("/api/auth/mfa/setup", json={"password": PASSWORD}).json()["secret"]
    assert secret not in db.query(User).one().totp_secret_encrypted


def test_change_password_closes_other_sessions(user, anon):
    anon.login("ana")
    body = {"current_password": PASSWORD, "new_password": "otra-clave-muy-larga"}
    assert user.post("/api/auth/password", json=body).status_code == 204
    assert user.get("/api/auth/me").status_code == 200
    assert anon.get("/api/auth/me").status_code == 401
    assert anon.login("ana").status_code == 401


def test_login_rate_limit(user, anon, settings):
    settings(rate_limit_login_identity=3)
    from app.security.rate_limit import limiter

    limiter.reset()
    body = {"identity": "ana", "password": "incorrecta-xx"}
    codes = [
        # Una cabecera falsificada no debe esquivar el límite.
        anon.post("/api/auth/login", json=body, headers={"X-Forwarded-For": f"1.1.1.{i}"})
        for i in range(4)
    ]
    assert [r.status_code for r in codes] == [401, 401, 401, 429]
    assert int(codes[-1].headers["Retry-After"]) > 0
