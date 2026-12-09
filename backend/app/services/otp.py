"""Codes 2FA stockés dans la table `two_factor_sessions` (et non plus en mémoire comme dans
server/otp.py de mamad) : ils survivent à un redémarrage et fonctionnent avec plusieurs workers.
Le code n'est jamais stocké en clair : on garde seulement son empreinte HMAC-SHA256.

Motif (« purpose ») : un code de connexion (login) ne peut pas servir à réinitialiser un mot de
passe (reset), et inversement. Le schéma SQL n'a pas de colonne pour ça : le motif entre dans
l'empreinte HMAC, donc un code présenté pour le mauvais motif est simplement « faux »."""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import TwoFactorSession, User


def utcnow() -> datetime:
    """Heure UTC « naïve » : les colonnes DATETIME de MySQL ne stockent pas de fuseau.
    created_at et expires_at sont TOUJOURS écrits par Python, dans le même référentiel,
    car NOW() côté MySQL est à l'heure de Paris (TZ du conteneur)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


PURPOSES = ("login", "reset")


def _hash(code: str, purpose: str = "login") -> str:
    message = f"{purpose}:{code}".encode()
    return hmac.new(get_settings().secret_key.encode(), message, hashlib.sha256).hexdigest()


def _pending(db: Session, user: User) -> TwoFactorSession | None:
    """Dernier code non encore validé de l'utilisateur (seul le dernier code est valable)."""
    return db.scalar(
        select(TwoFactorSession)
        .where(TwoFactorSession.user_id == user.id, TwoFactorSession.validated_at.is_(None))
        .order_by(TwoFactorSession.created_at.desc(), TwoFactorSession.id.desc())
        .limit(1)
    )


def has_pending(db: Session, user: User) -> bool:
    ch = _pending(db, user)
    return ch is not None and ch.expires_at > utcnow()


def seconds_before_resend(db: Session, user: User) -> int:
    ch = _pending(db, user)
    if ch is None:
        return 0
    elapsed = (utcnow() - ch.created_at).total_seconds()
    return max(0, int(get_settings().otp_resend_cooldown - elapsed))


def new_code(db: Session, user: User, ip: str | None = None, purpose: str = "login") -> tuple[str, TwoFactorSession]:
    """Crée un code (les anciens codes en attente sont supprimés) et le renvoie en clair pour l'e-mail."""
    s = get_settings()
    db.execute(delete(TwoFactorSession).where(TwoFactorSession.user_id == user.id,
                                              TwoFactorSession.validated_at.is_(None)))
    code = f"{secrets.randbelow(1_000_000):06d}"  # 6 chiffres, tirage cryptographique
    now = utcnow()
    challenge = TwoFactorSession(user_id=user.id, code_hash=_hash(code, purpose), channel="email", attempts=0,
                                 ip_address=ip, created_at=now, expires_at=now + timedelta(seconds=s.otp_ttl_seconds))
    db.add(challenge)
    db.commit()
    return code, challenge


def check(db: Session, user: User, code: str, purpose: str = "login") -> str:
    """Renvoie 'ok', 'missing', 'expired', 'too_many' ou 'wrong'. Le code est consommé dès qu'il est validé."""
    s = get_settings()
    ch = _pending(db, user)
    if ch is None:
        return "missing"
    if utcnow() > ch.expires_at:
        db.delete(ch)
        db.commit()
        return "expired"
    if ch.attempts >= s.otp_max_attempts:
        db.delete(ch)
        db.commit()
        return "too_many"
    if not hmac.compare_digest(ch.code_hash, _hash(code, purpose)):  # comparaison à temps constant
        ch.attempts += 1
        db.commit()
        return "wrong"
    ch.validated_at = utcnow()
    db.commit()
    return "ok"
