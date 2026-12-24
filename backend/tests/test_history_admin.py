from tests.conftest import wrong


def test_history_records_events_without_codes(user):
    card = user.new_card("Viajes")
    code = user.generate(card["id"])["code"]
    user.validate(card["id"], wrong(code))
    user.validate(card["id"], code)
    page = user.get("/api/history").json()
    kinds = [(e["event_type"], e["event_status"], e["detail"]) for e in page["items"]]
    assert ("code_validated", "success", "valid") in kinds
    assert ("code_validated", "rejected", "incorrect_code") in kinds
    assert ("code_generated", "success", "ttl_1h") in kinds
    event = page["items"][0]
    assert event["card_alias"] == "Viajes" and event["environment"] == "simulation"
    assert len(event["request_id"]) == 36
    assert "code" not in event
    assert user.get(f"/api/history/{event['id']}").json() == event


def test_request_id_matches_header(user):
    r = user.post("/api/cards", json={"alias": "x", "expiration_date": "2030-01-31"})
    newest = user.get("/api/history", params={"event_type": "card_created"}).json()["items"][0]
    assert newest["request_id"] == r.headers["X-Request-ID"]


def test_history_filters_and_paging(user):
    for i in range(5):
        user.new_card(f"t{i}")
    params = {"event_type": "card_created", "page_size": 2, "page": 3}
    page = user.get("/api/history", params=params).json()
    assert page["total"] == 5 and len(page["items"]) == 1
    assert user.get("/api/history", params={"status": "otro"}).status_code == 422
    assert user.get("/api/history", params={"page_size": 1000}).status_code == 422


def test_history_is_private_and_survives_card_deletion(user, make_user):
    card = user.new_card("Borrada")
    user.delete(f"/api/cards/{card['id']}")
    events = user.get("/api/history", params={"event_type": "card_created"}).json()["items"]
    assert events[0]["card_alias"] == "Borrada"
    assert make_user().get(f"/api/history/{events[0]['id']}").status_code == 404


def test_dashboard(user):
    card = user.new_card()
    code = user.generate(card["id"])["code"]
    user.validate(card["id"], wrong(code))
    data = user.get("/api/dashboard").json()
    assert data["stats"] == {
        "total_cards": 1, "codes_generated": 1, "codes_active": 1,
        "codes_accepted": 0, "codes_expired": 0, "validations_rejected": 1,
    }
    assert data["environment"]["operating_mode"] == "simulation"
    assert "NO UTILIZAR" in data["environment"]["banner"]


def test_admin_requires_role(user):
    for path in ("overview", "security-events", "users"):
        assert user.get(f"/api/admin/{path}").status_code == 403
    assert user.put("/api/system/settings", json={}).status_code == 403


def test_admin_overview_events_and_disable_user(admin, make_user):
    other = make_user("luis")
    assert admin.get("/api/admin/overview").json()["users_total"] == 2
    events = admin.get("/api/admin/security-events").json()["items"]
    assert "luis" in {e["username"] for e in events}

    ids = {u["username"]: u["id"] for u in admin.get("/api/admin/users").json()}
    path = f"/api/admin/users/{ids['luis']}"
    assert admin.patch(path, json={"status": "disabled"}).status_code == 200
    assert other.get("/api/auth/me").status_code == 401
    assert other.login("luis").status_code == 401
    own = admin.patch(f"/api/admin/users/{ids['jefa']}", json={"status": "disabled"})
    assert own.status_code == 409


def test_settings_apply(admin, user, anon):
    body = {"default_ttl_hours": 12, "max_failed_attempts": 3, "registration_enabled": False}
    assert admin.put("/api/system/settings", json=body).json() == body
    assert user.get("/api/system/settings").json() == body
    assert anon.register("tarde").status_code == 403
    card = user.new_card()
    code = user.generate(card["id"])["code"]
    for _ in range(3):
        user.validate(card["id"], wrong(code))
    assert user.validate(card["id"], code) == "code_locked"
    assert admin.put("/api/system/settings", json={"default_ttl_hours": 5}).status_code == 422
