"""Pruebas del adaptador con transporte simulado: nunca se contacta con Visa."""

import base64
import json
from datetime import timedelta

import httpx
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from pydantic import SecretStr, ValidationError

from app.cli import check_visa
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.database.base import utcnow
from app.integrations import registry
from app.integrations.visa_adapter import SandboxVisaProvider
from app.integrations.visa_mle import MleError, MleKeys

FAKE_PAN = "9" * 16  # No es un número de tarjeta válido.


def _write_pair(folder, password=None, stem="", key=None):
    key = key or ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "prueba")])
    cert = (
        x509.CertificateBuilder().subject_name(name).issuer_name(name)
        .public_key(key.public_key()).serial_number(1)
        .not_valid_before(utcnow() - timedelta(days=1))
        .not_valid_after(utcnow() + timedelta(days=9))
        .sign(key, hashes.SHA256())
    )
    encryption = (
        serialization.BestAvailableEncryption(password)
        if password else serialization.NoEncryption()
    )
    (folder / f"{stem}cert.pem").write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    (folder / f"{stem}key.pem").write_bytes(key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, encryption
    ))


@pytest.fixture(scope="module")
def rsa_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def sandbox(settings, tmp_path, rsa_key):
    cert, key = tmp_path / "cert.pem", tmp_path / "key.pem"
    cert.touch(), key.touch()
    _write_pair(tmp_path, stem="mle-", key=rsa_key)  # El mismo par hace de Visa y de cliente.
    current = settings(
        visa_provider="sandbox", visa_user_id="usuario", visa_password=SecretStr("clave"),
        visa_certificate_path=cert, visa_private_key_path=key,
        visa_mle_key_id="clave-mle",
        visa_mle_server_certificate_path=tmp_path / "mle-cert.pem",
        visa_mle_private_key_path=tmp_path / "mle-key.pem",
        visa_client_id="cliente", visa_agent_id="agente",
        visa_sandbox_test_pan=SecretStr(FAKE_PAN),
        visa_sandbox_test_pan_expiry=SecretStr("2030-12"),
    )

    def build(handler):
        return SandboxVisaProvider(current, httpx.MockTransport(handler))

    return build


def sent_body(request):
    """Descifra la petición como lo haría Visa."""
    return MleKeys.load(get_settings()).decrypt(json.loads(request.content)["encData"])


def generation_response(request):
    return httpx.Response(201, json={"dCVV2GenerationResponse": {
        "acctInfo": {"primryAcctNum": {"pan": int(FAKE_PAN), "panExpDt": "2030-12"}},
        "msgIdentfctn": {"tranId": 77},
        "dCVV2ItemList": [{"dCVV2GenerationResponse": {"x": "123"}}] * 2,
        "transctnReslts": {"actionCd": "00"},
    }})


def test_generate_matches_documented_contract(sandbox):
    seen = []

    def handler(request):
        seen.append(request)
        return generation_response(request)

    result = sandbox(handler).generate(2)
    request = seen[0]
    assert str(request.url) == (
        "https://sandbox.api.visa.com/dCVV2/v1/PanDB/dCVV2GenerationRequest"
    )
    expected = base64.b64encode(b"usuario:clave").decode()
    assert request.headers["authorization"] == f"Basic {expected}"
    assert request.headers["keyid"] == "clave-mle"
    assert set(json.loads(request.content)) == {"encData"} and FAKE_PAN.encode() not in request.content
    assert sent_body(request) == {
        "acctInfo": {"primryAcctNum": {"pan": int(FAKE_PAN), "panExpDt": "2030-12"}},
        "itemCount": 2,
        "cardAcceptr": {"clientId": "cliente"},
    }
    assert (result.transaction_id, result.action_code, result.items_returned) == ("77", "00", 2)
    assert FAKE_PAN not in repr(result) and "123" not in repr(result)


@pytest.mark.parametrize(
    ("method", "path", "key"),
    [("enroll", "Enroll", "Dcvv2EnrollResponse"),
     ("unenroll", "Unenroll", "Dcvv2UnenrollResponse"),
     ("inquire", "Inquiry", "Dcvv2InquiryResponse")],
)
def test_account_operations(sandbox, method, path, key):
    def handler(request):
        assert request.url.path == f"/dCVV2/v1/PanDB/{path}"
        assert sent_body(request)["agentId"] == "agente"
        return httpx.Response(201, json={key: {"msgIdentfctn": {"tranId": 1}}})

    assert getattr(sandbox(handler), method)().transaction_id == "1"


@pytest.mark.parametrize(
    ("status", "code"),
    [(401, "visa_auth_failed"), (402, "visa_application_error"), (403, "visa_forbidden"),
     (503, "visa_unavailable"), (500, "visa_error"), (302, "visa_error")],
)
def test_http_errors_are_sanitized(sandbox, status, code):
    with pytest.raises(AppError) as error:
        sandbox(lambda r: httpx.Response(status, text=f"detalle {FAKE_PAN}")).generate(1)
    assert error.value.code == code and FAKE_PAN not in error.value.message


@pytest.mark.parametrize("body", ["no es json", "{}", "[]", '{"dCVV2GenerationResponse": 5}'])
def test_unexpected_payload(sandbox, body):
    with pytest.raises(AppError) as error:
        sandbox(lambda r: httpx.Response(201, text=body)).generate(1)
    assert error.value.code == "visa_invalid_response"


def test_retry_only_when_safe(sandbox):
    calls = []

    def fail_with(exc):
        def handler(request):
            calls.append(1)
            raise exc("fallo", request=request)

        return sandbox(handler)

    for exc, method, expected in (
        (httpx.ReadTimeout, lambda p: p.generate(1), 1),
        (httpx.ReadTimeout, lambda p: p.enroll(), 1),
        (httpx.ReadTimeout, lambda p: p.inquire(), 2),
        (httpx.ConnectError, lambda p: p.generate(1), 2),
    ):
        calls.clear()
        with pytest.raises(AppError):
            method(fail_with(exc))
        assert len(calls) == expected


def test_logs_do_not_leak(sandbox, caplog):
    import logging

    logger = logging.getLogger("dcvv")
    logger.propagate = True
    try:
        with caplog.at_level(logging.INFO, "dcvv"):
            sandbox(generation_response).generate(1)
    finally:
        logger.propagate = False
    assert caplog.records
    text = " ".join(str(vars(r)) for r in caplog.records)
    assert FAKE_PAN not in text and "clave" not in text


def test_authenticate_is_reported_as_unavailable(sandbox):
    with pytest.raises(AppError) as error:
        sandbox(generation_response).authenticate()
    assert error.value.status_code == 501


def test_mock_routes_are_labelled(admin):
    status = admin.get("/api/visa/status").json()
    assert (status["provider"], status["status"]) == ("visa_mock", "mock")
    unsupported = [c["operation"] for c in status["capabilities"] if not c["supported"]]
    assert unsupported == ["authenticate"]
    data = admin.post(
        "/api/visa/generate", json={"provider": "visa_mock", "item_count": 3}
    ).json()
    assert data["visa_authorized"] is False and data["items_returned"] == 3
    assert "FICTICIA" in data["notice"]
    event = admin.get("/api/history", params={"event_type": "visa_generate"}).json()["items"][0]
    assert event["environment"] == "visa_mock"


def test_no_silent_fallback(admin, settings):
    body = {"provider": "visa_sandbox"}
    assert admin.post("/api/visa/generate", json=body).status_code == 409
    settings(visa_provider="sandbox")
    r = admin.post("/api/visa/generate", json=body)
    assert (r.status_code, r.json()["error"]["code"]) == (503, "visa_misconfigured")
    assert "VISA_USER_ID" in admin.get("/api/visa/status").json()["missing_configuration"]
    settings(visa_provider="disabled")
    assert admin.post("/api/visa/generate", json=body).json()["error"]["code"] == "visa_disabled"


def test_bad_certificate_is_reported(admin, sandbox):
    r = admin.post("/api/visa/inquiry", json={"provider": "visa_sandbox"})
    assert r.json()["error"]["code"] == "visa_certificate_error"


def test_simulation_works_with_visa_disabled(user, settings):
    settings(visa_provider="disabled")
    card = user.new_card()
    assert user.validate(card["id"], user.generate(card["id"])["code"]) == "valid"


def test_visa_requires_admin_and_rejects_pan(user, admin):
    assert user.get("/api/visa/status").status_code == 403
    assert user.post("/api/visa/enroll", json={"provider": "visa_mock"}).status_code == 403
    r = admin.post("/api/visa/enroll", json={"provider": "visa_mock", "pan": FAKE_PAN})
    assert r.status_code == 422 and FAKE_PAN not in r.text


def test_only_official_sandbox_host_and_mastercard_reserved():
    values = get_settings().model_dump()
    with pytest.raises(ValidationError):
        Settings(**values | {"visa_base_url": "https://api.visa.com"})
    with pytest.raises(ValidationError):
        Settings(**values | {"visa_environment": "production"})
    assert {p.name: p.status for p in registry.describe_providers()}["mastercard"] == "reserved"


def test_check_visa_command(sandbox, tmp_path, capsys, settings):
    _write_pair(tmp_path)
    check_visa()
    output = capsys.readouterr().out
    assert "correctos" in output and FAKE_PAN not in output and "clave\n" not in output

    own_key = (tmp_path / "key.pem").read_bytes()
    _write_pair(tmp_path)
    (tmp_path / "key.pem").write_bytes(own_key)  # clave de otro certificado
    with pytest.raises(SystemExit, match="no se corresponden"):
        check_visa()
    _write_pair(tmp_path, password=b"secreta")
    with pytest.raises(SystemExit, match="cifrada"):
        check_visa()
    settings(visa_client_id=None)
    with pytest.raises(SystemExit, match="VISA_CLIENT_ID"):
        check_visa()
    settings(visa_client_id="cliente")
    _write_pair(tmp_path)
    (tmp_path / "mle-cert.pem").write_text("no es un certificado")
    with pytest.raises(SystemExit, match="VISA_MLE"):
        check_visa()


def test_encrypted_response_is_read(sandbox):
    def handler(request):
        keys = MleKeys.load(get_settings())
        return httpx.Response(200, json=keys.encrypt(generation_response(request).json()))

    assert sandbox(handler).generate(2).items_returned == 2


def test_real_sandbox_shape_without_envelope(sandbox):
    """Estructura observada en el Sandbox el 2026-12-24, con valores ficticios."""
    body = {
        "acctInfo": {"primryAcctNum": {"pan": FAKE_PAN, "panExpDt": "2030-12"}},
        "transctnReslts": {"actionCd": "00"}, "msgIdentfctn": {"tranId": "abc"},
        "dCVV2ItemList": [{"dCVV2Value": "123", "dCVV2Expiry": "x"}],
    }

    def handler(request):
        return httpx.Response(200, json=MleKeys.load(get_settings()).encrypt(body))

    result = sandbox(handler).generate(1)
    assert (result.transaction_id, result.action_code, result.items_returned) == ("abc", "00", 1)
    assert FAKE_PAN not in repr(result) and "123" not in repr(result)


def test_mle_header_and_tampering(sandbox):
    keys = MleKeys.load(get_settings())
    token = keys.encrypt({"dato": 1})["encData"]
    head, *rest = token.split(".")
    header = json.loads(base64.urlsafe_b64decode(head + "=="))
    assert (header["alg"], header["enc"], header["kid"]) == ("RSA-OAEP-256", "A128GCM", "clave-mle")
    assert abs(header["iat"] / 1000 - utcnow().timestamp()) < 5
    assert len(rest) == 4 and keys.decrypt(token) == {"dato": 1}

    flipped = ("A" if rest[2][0] != "A" else "B") + rest[2][1:]
    for bad in ("", "a.b", token + ".x", ".".join([head, *rest[:2], flipped, rest[3]]), None):
        with pytest.raises(MleError):
            keys.decrypt(bad)
        with pytest.raises(AppError) as error:
            sandbox(lambda r, bad=bad: httpx.Response(200, json={"encData": bad})).generate(1)
        assert error.value.code == "visa_invalid_response"


def test_management_uses_its_own_test_data(sandbox, settings):
    settings(visa_management_client_id="gestion", visa_management_test_pan=SecretStr("8" * 16))
    provider = SandboxVisaProvider(get_settings())
    body = provider._account_body()
    assert body["cardAcceptr"]["clientId"] == "gestion"
    assert body["acctInfo"]["primryAcctNum"]["pan"] == int("8" * 16)


def test_tests_never_load_real_credentials():
    current = get_settings()
    assert Settings.model_config["env_file"] is None
    assert current.visa_user_id is None and current.visa_password is None


@pytest.mark.parametrize(
    ("value", "expected"),
    [("true", True), ("false", False), (True, True), ("otro", None), (None, None)],
)
def test_inquiry_reports_enrollment(admin, sandbox, monkeypatch, value, expected):
    provider = sandbox(lambda r: httpx.Response(200, json={
        "transctnReslts": {"actionCd": "00", "enrolled": value}, "msgIdentfctn": {"tranId": "1"},
    }))
    monkeypatch.setattr("app.api.visa.require_visa_provider", lambda requested: provider)
    r = admin.post("/api/visa/inquiry", json={"provider": "visa_sandbox"})
    assert r.status_code == 200 and r.json()["enrolled"] is expected
