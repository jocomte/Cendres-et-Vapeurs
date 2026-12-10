"""Jetons d'accès (JWT signé HS256) et leur révocation.

Un jeton est refusé avant son expiration (2 h) dans deux cas :
- le mot de passe du compte a changé : le jeton porte une empreinte du hash du mot de passe (`pwd`),
  qui ne correspond plus → toutes les sessions ouvertes, y compris un jeton volé, tombent d'un coup ;
- son titulaire s'est déconnecté : l'identifiant unique du jeton (`jti`) est mis sur liste noire jusqu'à
  son expiration. Cette liste vit en mémoire (un seul processus uvicorn) : un redémarrage de l'API l'efface,
  mais les jetons concernés expirent de toute façon au plus tard 2 h après leur émission.
"""
import hashlib
import hmac
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Protocol

import jwt
from fastapi import HTTPException

from app.core.config import get_settings

BEARER = {"WWW-Authenticate": "Bearer"}


class TokenSubject(Protocol):
    id: int
    password_hash: str


def password_fingerprint(password_hash: str) -> str:
    """Empreinte courte du hash du mot de passe, signée avec SECRET_KEY : elle ne révèle rien du hash."""
    key = get_settings().secret_key.encode()
    return hmac.new(key, f"pwd:{password_hash}".encode(), hashlib.sha256).hexdigest()[:16]


def create_access_token(user: TokenSubject, minutes: int | None = None, extra: dict | None = None) -> str:
    """Jeton d'accès. `sub` = id utilisateur ; le rôle est TOUJOURS relu en base à chaque requête.
    `extra` (nom, rôle) n'est qu'informatif, pour l'affichage côté front."""
    s = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        **(extra or {}),
        "sub": str(user.id),
        "type": "access",
        "jti": secrets.token_urlsafe(12),
        "pwd": password_fingerprint(user.password_hash),
        "iat": now,
        "exp": now + timedelta(minutes=minutes if minutes is not None else s.access_token_expire_minutes),
    }
    return jwt.encode(payload, s.secret_key, algorithm=s.jwt_algorithm)


def decode_token(token: str) -> dict:
    """Charge utile vérifiée (signature, expiration, type), ou 401. L'algorithme est imposé (refuse « alg: none »)."""
    s = get_settings()
    try:
        payload = jwt.decode(token, s.secret_key, algorithms=[s.jwt_algorithm],
                             options={"require": ["exp", "sub", "jti", "pwd"]})
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, "Session expirée, reconnectez-vous.", headers=BEARER)
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Jeton invalide.", headers=BEARER)
    if payload.get("type") != "access":
        raise HTTPException(401, "Jeton invalide.", headers=BEARER)
    try:
        payload["sub"] = int(payload["sub"])
    except (TypeError, ValueError):
        raise HTTPException(401, "Jeton invalide.", headers=BEARER)
    if is_revoked(payload["jti"]):
        raise HTTPException(401, "Session fermée, reconnectez-vous.", headers=BEARER)
    return payload


def check_still_valid(payload: dict, user: TokenSubject) -> None:
    """401 si le mot de passe a changé depuis l'émission du jeton."""
    if not hmac.compare_digest(str(payload.get("pwd", "")), password_fingerprint(user.password_hash)):
        raise HTTPException(401, "Mot de passe changé : reconnectez-vous.", headers=BEARER)


# ---------- Liste noire des jetons fermés par une déconnexion ----------
_revoked: dict[str, float] = {}  # jti → date d'expiration du jeton (secondes)
_lock = threading.Lock()


def revoke(payload: dict) -> None:
    now = time.time()
    with _lock:
        for jti in [j for j, exp in _revoked.items() if exp <= now]:  # ménage : un jeton expiré n'a plus à y être
            del _revoked[jti]
        _revoked[str(payload["jti"])] = float(payload["exp"])


def is_revoked(jti: str) -> bool:
    with _lock:
        return jti in _revoked


def reset_revocations() -> None:
    """Pour les tests."""
    with _lock:
        _revoked.clear()
