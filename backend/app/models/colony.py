"""Planning, notes de quart, télégraphe et journal. Miroir de database/mysql/schema.sql."""
from datetime import date, datetime, time

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, String, Text, Time, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base, BigId

EVENT_TYPES = ("ravitaillement", "maintenance", "couvre_feu", "conseil", "alerte", "filtres")


class ColonyEvent(Base):
    __tablename__ = "colony_events"
    __table_args__ = (
        CheckConstraint("event_type IN ('ravitaillement','maintenance','couvre_feu','conseil','alerte','filtres')",
                        name="type_valid"),
    )

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    event_type: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(255))
    event_date: Mapped[date] = mapped_column(Date, index=True)
    event_time: Mapped[time] = mapped_column(Time)
    created_by: Mapped[int | None] = mapped_column(BigId, ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class ShiftNote(Base):
    """Note de quart : une seule par (citoyen, jour, quart)."""
    __tablename__ = "shift_notes"
    __table_args__ = (
        CheckConstraint("shift IN ('matin','soir')", name="shift_valid"),
        UniqueConstraint("user_id", "note_date", "shift", name="uq_shift_notes_user_date_shift"),
    )

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    user_id: Mapped[int] = mapped_column(BigId, ForeignKey("users.id", ondelete="CASCADE"))
    note_date: Mapped[date] = mapped_column(Date, index=True)
    shift: Mapped[str] = mapped_column(String(10))
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class ShadowTelegraphMessage(Base):
    """Télégraphe de l'ombre (éditeurs et administrateurs)."""
    __tablename__ = "shadow_telegraph_messages"

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(BigId, ForeignKey("users.id", ondelete="SET NULL"))
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)


class SurvivorJournalLog(Base):
    """Journal public des survivants (acteur en texte : reste lisible après suppression d'un compte)."""
    __tablename__ = "survivor_journal_logs"
    __table_args__ = (CheckConstraint("kind IN ('info','ok','alert')", name="kind_valid"),)

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(BigId, ForeignKey("users.id", ondelete="SET NULL"))
    actor_label: Mapped[str] = mapped_column(String(100))
    message: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(String(10), default="info", server_default="info")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)
