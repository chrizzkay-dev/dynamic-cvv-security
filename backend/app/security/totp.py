"""TOTP (RFC 6238) con secreto cifrado en reposo y protección contra repetición."""

import base64
import hashlib
import hmac
import time

import pyotp
from cryptography.fernet import Fernet

from app.core.config import get_settings


def _fernet() -> Fernet:
    secret = get_settings().data_encryption_secret.get_secret_value().encode()
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(b"totp:" + secret).digest()))


def new_secret() -> tuple[str, str]:
    """Devuelve (secreto en claro, secreto cifrado)."""
    secret = pyotp.random_base32()
    return secret, _fernet().encrypt(secret.encode()).decode()


def provisioning_uri(secret: str, account: str) -> str:
    return pyotp.TOTP(secret).provisioning_uri(account, issuer_name="Dynamic CVV Security")


def matching_step(encrypted_secret: str, otp: str, last_step: int | None) -> int | None:
    """Paso temporal que coincide (±30 s) y no se ha usado antes, o None."""
    totp = pyotp.TOTP(_fernet().decrypt(encrypted_secret.encode()).decode())
    current = int(time.time()) // totp.interval
    for step in (current - 1, current, current + 1):
        if last_step is not None and step <= last_step:
            continue
        if hmac.compare_digest(totp.at(step * totp.interval).encode(), otp.encode()):
            return step
    return None
