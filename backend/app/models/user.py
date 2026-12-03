"""Rôles, utilisateurs, double authentification et journal d'accès.
Miroir de database/mysql/schema.sql : c'est CE fichier SQL qui crée les tables (docker compose)."""
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, SmallInteger, String, func, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base, BigId


class RoleRecord(Base):
    """Table `roles` : invite (0) < user (1) < editor (2) < admin (3)."""
    __tablename__ = "roles"
    __table_args__ = (CheckConstraint("code IN ('invite','user','editor','admin')", name="code_valid"),)

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, autoincrement=False)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    label: Mapped[str] = mapped_column(String(50))
    level: Mapped[int] = mapped_column(SmallInteger, unique=True)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    display_name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role_id: Mapped[int] = mapped_column(SmallInteger, ForeignKey("roles.id"), default=2, server_default="2", index=True)
    two_factor_enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime)

    # Le rôle est chargé avec l'utilisateur (une seule requête)
    role: Mapped[RoleRecord] = relationship(lazy="joined")


class TwoFactorSession(Base):
    """Code 2FA à 6 chiffres : stocké haché, expirant, 5 essais maximum."""
    __tablename__ = "two_factor_sessions"
    __table_args__ = (
        CheckConstraint("channel IN ('email','third_party')", name="channel_valid"),
        CheckConstraint("attempts BETWEEN 0 AND 5", name="attempts_range"),
        CheckConstraint("expires_at > created_at", name="expiry_after_creation"),
    )

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    user_id: Mapped[int] = mapped_column(BigId, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    code_hash: Mapped[str] = mapped_column(String(255))
    channel: Mapped[str] = mapped_column(String(20), default="email", server_default="email")
    attempts: Mapped[int] = mapped_column(SmallInteger, default=0, server_default="0")
    ip_address: Mapped[str | None] = mapped_column(String(45))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    validated_at: Mapped[datetime | None] = mapped_column(DateTime)


class AccessLog(Base):
    """Trace technique des accès (conservée même si l'utilisateur est supprimé)."""
    __tablename__ = "access_logs"

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(BigId, ForeignKey("users.id", ondelete="SET NULL"), index=True)
    ip_address: Mapped[str | None] = mapped_column(String(45))
    method: Mapped[str] = mapped_column(String(10))
    path: Mapped[str] = mapped_column(String(500))
    status_code: Mapped[int] = mapped_column(SmallInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)
