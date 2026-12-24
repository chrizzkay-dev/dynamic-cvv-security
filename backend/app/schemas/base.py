import re
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints

_PAN_LIKE = re.compile(r"\d(?:[\s.\-_/]*\d){11,}")


def reject_card_numbers(value: str) -> str:
    if _PAN_LIKE.search(value):
        raise ValueError("No introduzca números de tarjeta: solo se admiten datos ficticios.")
    return value


class Input(BaseModel):
    """Entrada estricta: un campo desconocido (pan, cvv, pin...) se rechaza."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Output(BaseModel):
    model_config = ConfigDict(from_attributes=True)


Alias = Annotated[
    str, StringConstraints(min_length=1, max_length=60), AfterValidator(reject_card_numbers)
]
Otp = Annotated[str, StringConstraints(pattern=r"^[0-9]{6}$")]
