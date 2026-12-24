import uuid
from datetime import timedelta

import pytest

from app.database.base import utcnow

FUTURE = (utcnow() + timedelta(days=400)).date().isoformat()


def test_create_list_update_delete(user):
    card = user.new_card("Pruebas")
    assert card["test_identifier"].startswith("SIM-VISA-") and card["status"] == "active"
    assert [c["id"] for c in user.get("/api/cards").json()] == [card["id"]]
    changed = user.patch(f"/api/cards/{card['id']}", json={"alias": "Otra", "status": "disabled"})
    assert (changed.json()["alias"], changed.json()["status"]) == ("Otra", "disabled")
    assert user.delete(f"/api/cards/{card['id']}").status_code == 204
    assert user.get(f"/api/cards/{card['id']}").status_code == 404


@pytest.mark.parametrize("field", ["pan", "cvv", "pin", "otp", "card_number", "test_identifier"])
def test_payment_fields_are_rejected_without_echo(user, field):
    body = {"alias": "x", "expiration_date": FUTURE, field: "4111111111111111"}
    r = user.post("/api/cards", json=body)
    assert r.status_code == 422 and "4111" not in r.text


@pytest.mark.parametrize("alias", ["4111111111111111", "mi 4111 1111-1111.1111", "", "x" * 61])
def test_alias_rules(user, alias):
    r = user.post("/api/cards", json={"alias": alias, "expiration_date": FUTURE})
    assert r.status_code == 422 and "1111" not in r.text


def test_other_networks_and_past_dates_rejected(user):
    body = {"alias": "x", "expiration_date": FUTURE, "network": "MASTERCARD"}
    assert user.post("/api/cards", json=body).status_code == 422
    body = {"alias": "x", "expiration_date": "2020-01-31"}
    assert user.post("/api/cards", json=body).status_code == 422


def test_cards_are_private(user, make_user):
    card = user.new_card()
    code = user.generate(card["id"])
    other = make_user("intruso")
    path = f"/api/cards/{card['id']}"
    assert other.get(path).status_code == 404
    assert other.patch(path, json={"alias": "x"}).status_code == 404
    assert other.delete(path).status_code == 404
    assert other.post("/api/cvv/generate", json={"card_id": card["id"]}).status_code == 404
    body = {"card_id": card["id"], "code": code["code"]}
    assert other.post("/api/cvv/validate", json=body).status_code == 404
    assert other.get(f"/api/cvv/status/{code['id']}").status_code == 404
    for action in ("invalidate", "expire"):
        r = other.post(f"/api/cvv/{action}", json={"code_id": code["id"]})
        assert r.status_code == 404
    assert user.validate(card["id"], code["code"]) == "valid"


def test_requires_login(anon):
    for path in ("/api/cards", "/api/history", "/api/dashboard", f"/api/cards/{uuid.uuid4()}"):
        assert anon.get(path).status_code == 401
    assert anon.post("/api/cvv/generate", json={"card_id": str(uuid.uuid4())}).status_code == 401
