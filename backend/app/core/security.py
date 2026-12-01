from datetime import datetime, timedelta, timezone

import jwt
from fastapi import HTTPException

from app.core.config import get_settings

BEARER = {"WWW-Authenticate": "Bearer"}


def create_access_token(user_id: int, minutes: int | None = None) -> str:
    """Jeton d'accès. Il ne contient QUE l'identité : le rôle est relu en base à chaque requête."""
    s = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=minutes if minutes is not None else s.access_token_expire_minutes),
    }
    return jwt.encode(payload, s.secret_key, algorithm=s.jwt_algorithm)


def decode_access_token(token: str) -> int:
    """Renvoie l'id utilisateur, ou lève une 401. L'algorithme est imposé (refuse « alg: none »)."""
    s = get_settings()
    try:
        payload = jwt.decode(token, s.secret_key, algorithms=[s.jwt_algorithm], options={"require": ["exp", "sub"]})
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, "Session expirée, reconnectez-vous.", headers=BEARER)
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Jeton invalide.", headers=BEARER)
    if payload.get("type") != "access":
        raise HTTPException(401, "Jeton invalide.", headers=BEARER)
    try:
        return int(payload["sub"])
    except (TypeError, ValueError):
        raise HTTPException(401, "Jeton invalide.", headers=BEARER)
