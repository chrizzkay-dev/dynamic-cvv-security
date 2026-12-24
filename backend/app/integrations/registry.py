"""Selección explícita de proveedor: nunca hay sustitución silenciosa."""

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.integrations.base import ProviderDescription
from app.integrations.local_provider import LocalSimulationProvider
from app.integrations.visa_adapter import (
    MockVisaProvider,
    SandboxVisaProvider,
    VisaDcvv2Provider,
)


def configured_visa_provider(settings: Settings | None = None) -> VisaDcvv2Provider | None:
    settings = settings or get_settings()
    match settings.visa_provider:
        case "mock":
            return MockVisaProvider()
        case "sandbox":
            return SandboxVisaProvider(settings)
        case _:
            return None


def require_visa_provider(requested: str) -> VisaDcvv2Provider:
    provider = configured_visa_provider()
    if provider is None:
        raise AppError(503, "visa_disabled", "La integración con Visa está desactivada.")
    if provider.name != requested:
        raise AppError(
            409, "visa_provider_mismatch",
            f"El proveedor solicitado no es el configurado ({provider.name}).",
        )
    return provider


def describe_providers() -> list[ProviderDescription]:
    visa = configured_visa_provider()
    return [
        LocalSimulationProvider().describe(),
        visa.describe()
        if visa
        else ProviderDescription("visa", "Visa", "disabled", "Integración desactivada."),
        ProviderDescription(
            "mastercard", "Mastercard", "reserved",
            "Sin implementar: requiere documentación oficial y acceso autorizado propios.",
        ),
    ]
