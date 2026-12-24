"""Message Level Encryption de Visa: JWE compacto con RSA-OAEP-256 y AES-GCM.

Formato según https://developer.visa.com/pages/encryption_guide: la petición se
cifra con el certificado de servidor MLE y la respuesta se descifra con la clave
privada MLE del proyecto.
"""

import base64
import json
import os
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from cryptography import x509
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey, RSAPublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import Settings

_KEY_BYTES = {"A128GCM": 16, "A256GCM": 32}
_TAG_BYTES = 16
_OAEP = padding.OAEP(padding.MGF1(hashes.SHA256()), hashes.SHA256(), None)


class MleError(Exception):
    """Clave o mensaje no válido. No incluye contenido del mensaje."""


def _encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


@dataclass(frozen=True)
class MleKeys:
    key_id: str
    server_key: RSAPublicKey
    private_key: RSAPrivateKey
    server_expires: datetime

    @classmethod
    def load(cls, settings: Settings) -> "MleKeys":
        try:
            certificate = x509.load_pem_x509_certificate(
                settings.visa_mle_server_certificate_path.read_bytes()
            )
            private_key = serialization.load_pem_private_key(
                settings.visa_mle_private_key_path.read_bytes(), password=None
            )
        except (OSError, TypeError, ValueError):
            raise MleError("Certificado o clave MLE no válidos") from None
        server_key = certificate.public_key()
        if not isinstance(server_key, RSAPublicKey) or not isinstance(private_key, RSAPrivateKey):
            raise MleError("MLE requiere claves RSA")
        return cls(
            settings.visa_mle_key_id, server_key, private_key, certificate.not_valid_after_utc
        )

    def encrypt(self, body: dict[str, Any]) -> dict[str, str]:
        header = {
            "alg": "RSA-OAEP-256", "enc": "A128GCM",
            "iat": int(time.time() * 1000), "kid": self.key_id,
        }
        protected = _encode(json.dumps(header, separators=(",", ":")).encode())
        content_key, nonce = os.urandom(_KEY_BYTES["A128GCM"]), os.urandom(12)
        sealed = AESGCM(content_key).encrypt(nonce, json.dumps(body).encode(), protected.encode())
        parts = (
            self.server_key.encrypt(content_key, _OAEP), nonce,
            sealed[:-_TAG_BYTES], sealed[-_TAG_BYTES:],
        )
        return {"encData": ".".join([protected, *map(_encode, parts)])}

    def decrypt(self, token: str) -> Any:
        try:
            protected, *rest = token.split(".")
            wrapped, nonce, ciphertext, tag = map(_decode, rest)
            header = json.loads(_decode(protected))
            if header["alg"] != "RSA-OAEP-256" or len(tag) != _TAG_BYTES:
                raise ValueError
            content_key = self.private_key.decrypt(wrapped, _OAEP)
            if len(content_key) != _KEY_BYTES[header["enc"]]:
                raise ValueError
            return json.loads(
                AESGCM(content_key).decrypt(nonce, ciphertext + tag, protected.encode())
            )
        except (AttributeError, InvalidTag, KeyError, TypeError, ValueError):
            raise MleError("Respuesta MLE no válida") from None
