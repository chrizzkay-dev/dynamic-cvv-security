from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

# Valores por defecto de argon2-cffi (Argon2id, perfil RFC 9106 de memoria baja).
_hasher = PasswordHasher()
# Se verifica cuando el usuario no existe, para igualar el tiempo de respuesta.
_DUMMY_HASH = _hasher.hash("usuario-inexistente")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        _hasher.verify(password_hash or _DUMMY_HASH, password)
    except (VerificationError, InvalidHashError):
        return False
    return password_hash is not None


def needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)
