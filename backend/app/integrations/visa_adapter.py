"""Adaptador de Visa dCVV2 Generate (Visa Developer Sandbox).

Rutas, esquemas y autenticación tomados de la documentación oficial consultada
el 2026-12-24 (ver documentation/VISA_INTEGRATION.md). Lo que Visa no documenta
públicamente no se implementa: se declara como no disponible.
"""

import json
import ssl
import time
from abc import abstractmethod
from dataclasses import dataclass
from typing import Any, Literal

import httpx

from app.core.config import Settings
from app.core.errors import AppError
from app.core.logging import log
from app.integrations.base import ProviderDescription, ProviderStatus, SecurityCodeProvider
from app.integrations.visa_mle import MleError, MleKeys

BASE_PATH = "/dCVV2/v1/PanDB"

Operation = Literal["generate", "enroll", "unenroll", "inquiry"]


@dataclass(frozen=True)
class _Spec:
    path: str
    response_key: str
    # Solo una consulta puede repetirse tras enviarse sin efectos secundarios.
    safe_to_retry: bool = False


OPERATIONS: dict[Operation, _Spec] = {
    "generate": _Spec(f"{BASE_PATH}/dCVV2GenerationRequest", "dCVV2GenerationResponse"),
    "enroll": _Spec(f"{BASE_PATH}/Enroll", "Dcvv2EnrollResponse"),
    "unenroll": _Spec(f"{BASE_PATH}/Unenroll", "Dcvv2UnenrollResponse"),
    "inquiry": _Spec(f"{BASE_PATH}/Inquiry", "Dcvv2InquiryResponse", safe_to_retry=True),
}

AUTHENTICATE_UNAVAILABLE = (
    "La documentación pública de Visa consultada no incluye un endpoint dCVV2 Authenticate."
)


@dataclass(frozen=True)
class VisaResult:
    """Resultado sin PAN ni códigos: se descartan dentro del adaptador."""

    operation: Operation
    transaction_id: str | None
    action_code: str | None
    items_returned: int | None = None
    enrolled: bool | None = None  # Solo lo informa la consulta.


class VisaDcvv2Provider(SecurityCodeProvider):
    name: Literal["visa_mock", "visa_sandbox"]
    environment: Literal["mock", "sandbox"]

    @abstractmethod
    def generate(self, item_count: int) -> VisaResult: ...

    @abstractmethod
    def enroll(self) -> VisaResult: ...

    @abstractmethod
    def unenroll(self) -> VisaResult: ...

    @abstractmethod
    def inquire(self) -> VisaResult: ...

    def authenticate(self) -> VisaResult:
        raise AppError(501, "visa_capability_unavailable", AUTHENTICATE_UNAVAILABLE)


class MockVisaProvider(VisaDcvv2Provider):
    """Respuestas fijas y etiquetadas. No contacta con Visa ni emite códigos."""

    name = "visa_mock"
    environment = "mock"

    def describe(self) -> ProviderDescription:
        return ProviderDescription(
            self.name, "Visa (simulador de respuestas)", "mock",
            "Respuestas ficticias. No hay comunicación con Visa.",
        )

    def _result(self, operation: Operation, items: int | None = None) -> VisaResult:
        return VisaResult(operation, f"MOCK-{operation.upper()}", "MOCK", items)

    def generate(self, item_count: int) -> VisaResult:
        return self._result("generate", item_count)

    def enroll(self) -> VisaResult:
        return self._result("enroll")

    def unenroll(self) -> VisaResult:
        return self._result("unenroll")

    def inquire(self) -> VisaResult:
        return self._result("inquiry")


_REQUIRED = (
    "visa_user_id",
    "visa_password",
    "visa_certificate_path",
    "visa_private_key_path",
    "visa_mle_key_id",
    "visa_mle_server_certificate_path",
    "visa_mle_private_key_path",
    "visa_client_id",
    "visa_agent_id",
    "visa_sandbox_test_pan",
    "visa_sandbox_test_pan_expiry",
)


def missing_configuration(settings: Settings) -> list[str]:
    missing = [name.upper() for name in _REQUIRED if not getattr(settings, name)]
    for name in (
        "visa_certificate_path", "visa_private_key_path", "visa_ca_path",
        "visa_mle_server_certificate_path", "visa_mle_private_key_path",
    ):
        path = getattr(settings, name)
        if path and not path.is_file():
            missing.append(f"{name.upper()} (archivo no encontrado)")
    for name in ("visa_sandbox_test_pan", "visa_management_test_pan"):
        pan = getattr(settings, name)
        if pan and not pan.get_secret_value().isdigit():
            missing.append(f"{name.upper()} (debe contener solo dígitos)")
    return missing


def build_ssl_context(settings: Settings) -> ssl.SSLContext:
    """Contexto mTLS. Falla si el certificado y la clave no se corresponden."""
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    if settings.visa_ca_path:
        context.load_verify_locations(settings.visa_ca_path)
    # Con contraseña vacía, una clave cifrada da error en vez de esperar en la consola.
    context.load_cert_chain(
        settings.visa_certificate_path, settings.visa_private_key_path, password=""
    )
    return context


class SandboxVisaProvider(VisaDcvv2Provider):
    """Cliente real del Sandbox: Two-Way SSL, HTTP Basic y cifrado de mensajes (MLE)."""

    name = "visa_sandbox"
    environment = "sandbox"

    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None):
        self._settings = settings
        self._transport = transport  # Solo para pruebas.

    def describe(self) -> ProviderDescription:
        missing = missing_configuration(self._settings)
        status: ProviderStatus = "misconfigured" if missing else "ready"
        detail = (
            f"Faltan {len(missing)} valores de configuración."
            if missing
            else "Configuración completa. La conexión se comprueba al realizar una operación."
        )
        return ProviderDescription(self.name, "Visa Developer Sandbox", status, detail)

    def generate(self, item_count: int) -> VisaResult:
        s = self._settings
        return self._send(
            "generate",
            lambda: {
                "acctInfo": {
                    "primryAcctNum": {
                        # La especificación OpenAPI de Visa declara "pan" como integer.
                        "pan": int(s.visa_sandbox_test_pan.get_secret_value()),
                        "panExpDt": s.visa_sandbox_test_pan_expiry.get_secret_value(),
                    }
                },
                "itemCount": item_count,
                "cardAcceptr": {"clientId": s.visa_client_id},
            },
        )

    def enroll(self) -> VisaResult:
        return self._send("enroll", self._account_body)

    def unenroll(self) -> VisaResult:
        return self._send("unenroll", self._account_body)

    def inquire(self) -> VisaResult:
        return self._send("inquiry", self._account_body)

    def _account_body(self) -> dict[str, Any]:
        s = self._settings
        pan = s.visa_management_test_pan or s.visa_sandbox_test_pan
        return {
            "agentId": s.visa_agent_id,
            "acctInfo": {"primryAcctNum": {"pan": int(pan.get_secret_value())}},
            "cardAcceptr": {"clientId": s.visa_management_client_id or s.visa_client_id},
        }

    def _client(self) -> httpx.Client:
        s = self._settings
        options: dict[str, Any] = {}
        if self._transport:
            options["transport"] = self._transport
        else:
            options["verify"] = build_ssl_context(s)
        return httpx.Client(
            base_url=s.visa_base_url,
            auth=(s.visa_user_id, s.visa_password.get_secret_value()),
            headers={"keyId": s.visa_mle_key_id},
            timeout=s.visa_timeout_seconds,
            follow_redirects=False,
            trust_env=False,
            **options,
        )

    def _send(self, operation: Operation, build_body) -> VisaResult:
        if missing_configuration(self._settings):
            raise AppError(
                503, "visa_misconfigured",
                "El Sandbox de Visa no está configurado por completo. Revise el estado de Visa.",
            )
        spec = OPERATIONS[operation]
        started = time.monotonic()
        try:
            keys = MleKeys.load(self._settings)
            with self._client() as client:
                response = self._post_with_retry(client, spec, keys.encrypt(build_body()))
        except (MleError, OSError) as exc:  # ssl.SSLError es un OSError.
            log("visa_tls_error", level=40, operation=operation, error=type(exc).__name__)
            raise AppError(
                503, "visa_certificate_error", "No se pudo cargar el certificado o la clave de Visa."
            ) from None
        except httpx.TimeoutException:
            log("visa_timeout", level=40, operation=operation)
            raise AppError(
                504, "visa_timeout",
                "Visa no respondió a tiempo. El resultado de la operación es desconocido.",
            ) from None
        except httpx.HTTPError as exc:
            log("visa_network_error", level=40, operation=operation, error=type(exc).__name__)
            raise AppError(502, "visa_unreachable", "No se pudo contactar con Visa.") from None

        log(
            "visa_response", operation=operation, http_status=response.status_code,
            elapsed_ms=round((time.monotonic() - started) * 1000),
        )
        return self._parse(operation, spec, response, keys)

    @staticmethod
    def _post_with_retry(client: httpx.Client, spec: _Spec, body: dict) -> httpx.Response:
        try:
            return client.post(spec.path, json=body)
        except (httpx.ConnectError, httpx.ConnectTimeout):
            pass  # La petición no llegó a enviarse: repetir es seguro.
        except httpx.TransportError:
            if not spec.safe_to_retry:
                raise
        time.sleep(0.3)
        return client.post(spec.path, json=body)

    @staticmethod
    def _parse(
        operation: Operation, spec: _Spec, response: httpx.Response, keys: MleKeys
    ) -> VisaResult:
        # El cuerpo de error no se propaga ni se registra: podría contener datos de cuenta.
        errors = {
            401: ("visa_auth_failed", "Visa rechazó las credenciales."),
            402: ("visa_application_error", "Visa informó un error de aplicación."),
            403: ("visa_forbidden", "Visa denegó el acceso. Revise clientId y permisos."),
            503: ("visa_unavailable", "Visa indicó que el mensaje no es válido o no se admite."),
        }
        if response.status_code not in (200, 201):
            code, message = errors.get(
                response.status_code, ("visa_error", "Visa devolvió una respuesta inesperada.")
            )
            raise AppError(502, code, message)
        try:
            data = response.json()
            if "encData" in data:
                data = keys.decrypt(data["encData"])
            # La referencia muestra una envoltura; el Sandbox real responde sin ella.
            payload = data.get(spec.response_key, data)
            if "transctnReslts" not in payload and "msgIdentfctn" not in payload:
                raise KeyError(spec.response_key)
            items = payload.get("dCVV2ItemList")
            transaction = (payload.get("msgIdentfctn") or {}).get("tranId")
            results = payload.get("transctnReslts") or {}
            action = results.get("actionCd")
            # El Sandbox lo envía como texto. Otro valor se trata como no informado.
            enrolled = {"true": True, "false": False}.get(str(results.get("enrolled")).lower())
        except (MleError, json.JSONDecodeError, KeyError, TypeError, AttributeError):
            raise AppError(
                502, "visa_invalid_response", "La respuesta de Visa no tiene el formato documentado."
            ) from None
        return VisaResult(
            operation,
            str(transaction) if transaction is not None else None,
            str(action) if action is not None else None,
            len(items) if isinstance(items, list) else None,
            enrolled,
        )
