from typing import Literal

from pydantic import Field

from app.schemas.base import Input, Output

VisaProviderName = Literal["visa_mock", "visa_sandbox"]


class VisaRequest(Input):
    """El proveedor es obligatorio y debe coincidir con el configurado.

    No existe campo para PAN: la tarjeta de prueba se configura en el servidor.
    """

    provider: VisaProviderName


class VisaGenerateRequest(VisaRequest):
    # La documentación oficial admite de 1 a 24 códigos por llamada.
    item_count: int = Field(default=1, ge=1, le=24)


class VisaOperationResponse(Output):
    provider: VisaProviderName
    environment: Literal["mock", "sandbox"]
    operation: str
    visa_authorized: bool
    transaction_id: str | None
    action_code: str | None
    items_returned: int | None
    enrolled: bool | None
    notice: str


class VisaCapability(Output):
    operation: str
    supported: bool
    detail: str


class VisaStatusResponse(Output):
    provider: Literal["disabled", "visa_mock", "visa_sandbox"]
    status: Literal["disabled", "mock", "ready", "misconfigured"]
    environment: str
    missing_configuration: list[str]
    capabilities: list[VisaCapability]
