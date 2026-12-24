import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, UTCDateTime, utcnow


class SecurityEvent(Base):
    __tablename__ = "security_events"
    __table_args__ = (
        CheckConstraint("event_status IN ('success','rejected','info')", name="event_status"),
        Index("ix_security_events_user_created", "user_id", "created_at"),
        Index("ix_security_events_created", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    # Copia del alias: el historial sobrevive al borrado de la tarjeta.
    card_alias: Mapped[str | None] = mapped_column(String(60))
    event_type: Mapped[str] = mapped_column(String(40))
    event_status: Mapped[str] = mapped_column(String(16))
    detail: Mapped[str | None] = mapped_column(String(80))
    request_id: Mapped[str] = mapped_column(String(36))
    environment: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class SystemSetting(Base):
    __tablename__ = "system_settings"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    setting_name: Mapped[str] = mapped_column(String(60), unique=True)
    setting_value: Mapped[str] = mapped_column(String(200))
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)
