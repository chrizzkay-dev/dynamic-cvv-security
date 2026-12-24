from alembic import context

import app.models  # noqa: F401  (registra los modelos)
from app.database.base import Base, UTCDateTime
from app.database.session import get_engine


def render_item(type_, obj, _autogen_context):
    if type_ == "type" and isinstance(obj, UTCDateTime):
        return "sa.DateTime(timezone=True)"
    return False


if context.is_offline_mode():
    raise SystemExit("Las migraciones se ejecutan con conexión a la base de datos.")

with get_engine().connect() as connection:
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        render_as_batch=connection.dialect.name == "sqlite",
        render_item=render_item,
    )
    with context.begin_transaction():
        context.run_migrations()
