import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import StringConstraints

from app.schemas.base import Input, Output

SIMULATED_LABEL = "SIMULADO — NO UTILIZAR PARA COMPRAS REALES"
TtlHours = Literal[1, 2, 6, 12, 18]


class GenerateRequest(Input):
    card_id: uuid.UUID
    ttl_hours: TtlHours | None = None


class ValidateRequest(Input):
    card_id: uuid.UUID
    code: Annotated[str, StringConstraints(pattern=r"^[0-9]{3}$")]


class CodeRequest(Input):
    code_id: uuid.UUID


class CodeStatusResponse(Output):
    id: uuid.UUID
    card_id: uuid.UUID
    status: Literal["active", "consumed", "expired", "invalidated", "locked"]
    created_at: datetime
    expires_at: datetime
    consumed_at: datetime | None
    provider: Literal["local_simulation"] = "local_simulation"
    simulated: Literal[True] = True
    label: str = SIMULATED_LABEL


class GeneratedCodeResponse(CodeStatusResponse):
    code: str


class ValidationResponse(Output):
    accepted: bool
    result: str
    message: str
    provider: Literal["local_simulation"] = "local_simulation"
    simulated: Literal[True] = True
