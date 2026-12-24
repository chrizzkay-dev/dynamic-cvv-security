"""Interfaz de proveedor, independiente de la red de tarjetas."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal

ProviderStatus = Literal["active", "mock", "ready", "misconfigured", "disabled", "reserved"]


@dataclass(frozen=True)
class ProviderDescription:
    name: str
    label: str
    status: ProviderStatus
    detail: str


class SecurityCodeProvider(ABC):
    """Contrato mínimo de todo proveedor. Las operaciones propias de cada red
    se definen en subinterfaces basadas en su documentación oficial."""

    @abstractmethod
    def describe(self) -> ProviderDescription: ...
