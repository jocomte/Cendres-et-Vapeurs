"""Vérification du jeton JWT et des rôles, partagée par toutes les routes.

Principe : le jeton prouve QUI est connecté ; le RÔLE est toujours relu en base.
Un rôle retiré par un admin prend donc effet immédiatement sur l'API.
"""
import jwt
from fastapi import Depends, Header, HTTPException

import users
from config import JWT_SECRET

LEVELS = {"invite": 0, "user": 1, "editor": 2, "admin": 3}


def user_from_token(token: str) -> dict | None:
    """Renvoie le compte (lu en base) correspondant au jeton, ou None s'il est invalide/expiré."""
    try:
        data = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None
    return users.find(data.get("sub", ""))


def level_of(user: dict | None) -> int:
    return LEVELS.get(user["role"], 0) if user else 0


def _bearer(authorization: str) -> str:
    return authorization.removeprefix("Bearer ").strip()


def current_user(authorization: str = Header(default="")) -> dict:
    """Dépendance FastAPI : compte connecté obligatoire (sinon 401)."""
    token = _bearer(authorization)
    if not token:
        raise HTTPException(status_code=401, detail="connexion requise pour cette action.")
    user = user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="session expirée, reconnectez-vous.")
    return user


def optional_user(authorization: str = Header(default="")) -> dict | None:
    """Dépendance FastAPI : compte connecté facultatif (les invités passent, avec None)."""
    return user_from_token(_bearer(authorization)) if authorization else None


def require(level: int):
    """Dépendance FastAPI : refuse (403) si le rôle est trop bas."""
    def check(user: dict = Depends(current_user)) -> dict:
        if level_of(user) < level:
            raise HTTPException(status_code=403, detail="accréditation insuffisante.")
        return user
    return check
