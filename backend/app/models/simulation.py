import uuid
from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, ForeignKey, Index, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, UTCDateTime, utcnow


class SimulatedCard(Base):
    """Tarjeta ficticia. No tiene, a propósito, ninguna columna para PAN, PIN u OTP."""

    __tablename__ = "simulated_cards"
    __table_args__ = (CheckConstraint("status IN ('active','disabled')", name="status"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    alias: Mapped[str] = mapped_column(String(60))
    network: Mapped[str] = mapped_column(String(20))
    test_identifier: Mapped[str] = mapped_column(String(40), unique=True)
    expiration_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(16), default="active")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class SimulatedCode(Base):
    __tablename__ = "simulated_codes"
    __table_args__ = (
        CheckConstraint(
            "status IN ('active','consumed','expired','invalidated','locked')", name="status"
        ),
        # La base de datos garantiza un único código activo por tarjeta.
        Index(
            "uq_simulated_codes_one_active",
            "simulated_card_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
            sqlite_where=text("status = 'active'"),
        ),
        Index("ix_simulated_codes_card_created", "simulated_card_id", "created_at"),
        Index("ix_simulated_codes_status_expires", "status", "expires_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    simulated_card_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("simulated_cards.id", ondelete="CASCADE")
    )
    code_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)
    consumed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    failed_attempts: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(16), default="active")
