"""Descriptor del proveedor local; la lógica vive en app.services.simulator."""

from app.integrations.base import ProviderDescription, SecurityCodeProvider


class LocalSimulationProvider(SecurityCodeProvider):
    def describe(self) -> ProviderDescription:
        return ProviderDescription(
            "local_simulation", "Simulación local", "active",
            "Códigos aleatorios ficticios. No requiere credenciales.",
        )
