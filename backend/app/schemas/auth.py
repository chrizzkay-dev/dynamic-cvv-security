import uuid
from datetime import datetime
from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    computed_field,
)

from app.schemas.base import Input, Otp, Output, reject_card_numbers

NewPassword = Annotated[str, Field(min_length=12, max_length=128)]
AnyPassword = Annotated[str, Field(min_length=1, max_length=128)]


class _RawInput(BaseModel):
    """Sin recortar espacios: forman parte de la contraseña."""

    model_config = ConfigDict(extra="forbid")


class RegisterRequest(_RawInput):
    username: Annotated[
        str,
        StringConstraints(to_lower=True, pattern=r"^[a-zA-Z0-9_.\-]{3,40}$"),
        AfterValidator(reject_card_numbers),
    ]
    email: Annotated[EmailStr, AfterValidator(str.lower), AfterValidator(reject_card_numbers)]
    password: NewPassword


class LoginRequest(_RawInput):
    identity: Annotated[
        str,
        StringConstraints(strip_whitespace=True, to_lower=True, min_length=3, max_length=254),
    ]
    password: AnyPassword
    otp: Otp | None = None


class PasswordChangeRequest(_RawInput):
    current_password: AnyPassword
    new_password: NewPassword


class PasswordConfirmRequest(_RawInput):
    password: AnyPassword


class MfaEnableRequest(Input):
    otp: Otp


class MfaDisableRequest(_RawInput):
    password: AnyPassword
    otp: Otp


class MfaSetupResponse(Output):
    secret: str
    provisioning_uri: str


class UserResponse(Output):
    id: uuid.UUID
    username: str
    email: str
    role: str
    status: str
    created_at: datetime
    mfa_enabled_at: datetime | None = Field(exclude=True)

    @computed_field
    @property
    def mfa_enabled(self) -> bool:
        return self.mfa_enabled_at is not None


class SessionResponse(Output):
    user: UserResponse
    csrf_token: str
