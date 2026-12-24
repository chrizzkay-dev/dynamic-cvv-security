import uuid
from datetime import UTC, date, datetime
from typing import Annotated, Literal

from pydantic import AfterValidator

from app.schemas.base import Alias, Input, Output

CardStatus = Literal["active", "disabled"]


def _future(value: date) -> date:
    today = datetime.now(UTC).date()
    if value <= today:
        raise ValueError("La fecha de vencimiento debe ser futura.")
    if value.year > today.year + 20:
        raise ValueError("La fecha de vencimiento es demasiado lejana.")
    return value


class CardCreate(Input):
    alias: Alias
    # Punto de extensión: otra red exige su propio proveedor y documentación oficial.
    network: Literal["VISA_SIM"] = "VISA_SIM"
    expiration_date: Annotated[date, AfterValidator(_future)]


class CardUpdate(Input):
    alias: Alias | None = None
    status: CardStatus | None = None


class CardResponse(Output):
    id: uuid.UUID
    alias: str
    network: str
    test_identifier: str
    expiration_date: date
    status: CardStatus
    created_at: datetime
