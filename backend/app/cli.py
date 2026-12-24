"""Tareas administrativas: python -m app.cli promote-admin correo@ejemplo.com"""

import argparse

from sqlalchemy import select

from app.database.session import get_session_factory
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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("promote-admin").add_argument("email")
    args = parser.parse_args()
    promote_admin(args.email)
