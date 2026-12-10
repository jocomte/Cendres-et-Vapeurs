from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.roles import Role, role_of
from app.core.security import BEARER, decode_access_token
from app.db.session import get_db
from app.models import User

# auto_error=False : c'est NOTRE gestionnaire qui renvoie le JSON {"status", "detail"}
bearer_scheme = HTTPBearer(auto_error=False)

FORBIDDEN_DETAIL = {
    Role.USER: "Accréditation Utilisateur requise.",
    Role.EDITOR: "Réservé aux éditeurs et administrateurs.",
    Role.ADMIN: "Réservé aux administrateurs.",
}


def get_current_user_optional(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User | None:
    """Pas de jeton = Invité (None). Jeton présent mais faux/expiré = 401. Le rôle vient de la BASE."""
    if creds is None:
        return None
    user = db.get(User, decode_access_token(creds.credentials))
    if user is None or not user.is_active:
        raise HTTPException(401, "Compte introuvable ou désactivé.", headers=BEARER)
    return user


def require_role(minimum: Role):
    """Usage : user: User = Depends(require_role(Role.EDITOR)).
    401 = non identifié, 403 = identifié mais accréditation insuffisante."""

    def checker(user: User | None = Depends(get_current_user_optional)) -> User | None:
        if minimum == Role.INVITE:
            return user
        if user is None:
            raise HTTPException(401, "Authentification requise.", headers=BEARER)
        if role_of(user) < minimum:
            raise HTTPException(403, FORBIDDEN_DETAIL[minimum])
        return user

    return checker


def user_from_token(db: Session, token: str | None) -> User | None:
    """Jeton passé hors en-tête (premier message du WebSocket du télégraphe) → compte actif, ou None s'il est
    absent, invalide, expiré ou si le compte est désactivé. Le rôle est relu en base."""
    if not token:
        return None
    try:
        user = db.get(User, decode_access_token(token))
    except HTTPException:
        return None
    return user if user is not None and user.is_active else None
