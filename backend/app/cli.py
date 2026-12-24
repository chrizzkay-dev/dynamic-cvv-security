"""Tareas administrativas: python -m app.cli promote-admin CORREO | check-visa"""

import argparse
import ssl

from cryptography import x509

from sqlalchemy import select

from app.core.config import get_settings
from app.database.base import utcnow
from app.database.session import get_session_factory
from app.integrations.visa_adapter import build_ssl_context, missing_configuration
from app.integrations.visa_mle import MleError, MleKeys
from app.models import User
from app.services.events import record_event


def promote_admin(email: str) -> None:
    with get_session_factory()() as db:
        user = db.scalar(select(User).where(User.email == email.lower()))
        if not user:
            raise SystemExit("No existe ninguna cuenta con ese correo. Regístrela primero.")
        user.role = "admin"
        record_event(db, "role_changed", "success", user_id=user.id, detail="admin")
        db.commit()
        print(f"{user.username} ahora es administrador.")


def check_visa() -> None:
    """Revisa la configuración local de Visa. No envía nada ni muestra secretos."""
    settings = get_settings()
    if missing := missing_configuration(settings):
        raise SystemExit("Falta en .env:\n  - " + "\n  - ".join(missing))
    try:
        build_ssl_context(settings)
        certificate = x509.load_pem_x509_certificate(settings.visa_certificate_path.read_bytes())
    except (ssl.SSLError, OSError, ValueError):
        raise SystemExit(
            "El certificado y la clave no son PEM válidos, no se corresponden o la clave está cifrada."
        ) from None
    try:
        mle_expires = MleKeys.load(settings).server_expires
    except MleError as exc:
        raise SystemExit(f"{exc}. Revise las variables VISA_MLE_*.") from None
    if min(certificate.not_valid_after_utc, mle_expires) <= utcnow():
        raise SystemExit("Algún certificado está vencido.")
    print(f"Certificado y clave correctos. Vence el {certificate.not_valid_after_utc:%Y-%m-%d}.")
    if settings.visa_provider != "sandbox":
        print("Para usar el Sandbox, ponga VISA_PROVIDER=sandbox y reinicie el backend.")
    print("No se ha contactado con Visa.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("promote-admin").add_argument("email")
    commands.add_parser("check-visa")
    args = parser.parse_args()
    if args.command == "check-visa":
        check_visa()
    else:
        promote_admin(args.email)
