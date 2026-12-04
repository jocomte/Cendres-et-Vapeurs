"""Génération et vérification des codes 2FA.

Les codes sont gardés en mémoire (dictionnaire) : suffisant pour la démo.
En production on les mettrait dans PostgreSQL ou Redis.
Le code n'est jamais stocké en clair : on garde seulement son empreinte (hash).
"""
import hashlib
import hmac
import secrets
import time
from dataclasses import dataclass, field

from config import JWT_SECRET, OTP_MAX_ATTEMPTS, OTP_TTL, RESEND_COOLDOWN


@dataclass
class Challenge:
    code_hash: str
    role: str
    expires_at: float
    purpose: str = "login"  # "login" (connexion) ou "reset" (changement de mot de passe)
    sent_at: float = field(default_factory=time.time)
    attempts: int = 0


_challenges: dict[str, Challenge] = {}


def _hash(code: str) -> str:
    return hmac.new(JWT_SECRET.encode(), code.encode(), hashlib.sha256).hexdigest()


def new_code(email: str, role: str, purpose: str = "login") -> str:
    """Crée (ou remplace) le code d'un citoyen et le renvoie en clair pour l'e-mail."""
    code = f"{secrets.randbelow(1_000_000):06d}"  # 6 chiffres, tirage cryptographique
    _challenges[email] = Challenge(code_hash=_hash(code), role=role, expires_at=time.time() + OTP_TTL, purpose=purpose)
    return code


def get(email: str) -> Challenge | None:
    return _challenges.get(email)


def seconds_before_resend(email: str) -> int:
    ch = _challenges.get(email)
    if not ch:
        return 0
    return max(0, int(ch.sent_at + RESEND_COOLDOWN - time.time()))


def check(email: str, code: str, purpose: str = "login") -> tuple[bool, str, Challenge | None]:
    """Renvoie (ok, raison, challenge). Le code est détruit dès qu'il est validé."""
    ch = _challenges.get(email)
    if not ch or ch.purpose != purpose:  # un code de réinitialisation ne sert pas à se connecter (et inversement)
        return False, "missing", None
    if time.time() > ch.expires_at:
        _challenges.pop(email, None)
        return False, "expired", None
    if ch.attempts >= OTP_MAX_ATTEMPTS:
        _challenges.pop(email, None)
        return False, "too_many", None
    if not hmac.compare_digest(ch.code_hash, _hash(code)):  # comparaison à temps constant
        ch.attempts += 1
        return False, "wrong", ch
    _challenges.pop(email, None)
    return True, "ok", ch
