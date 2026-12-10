"""Jetons de test : comme ceux de /verify-2fa, ils portent l'empreinte du mot de passe du compte."""
from types import SimpleNamespace

from app.core.security import create_access_token
from app.db.session import SessionLocal
from app.models import User


def token_for(user_id: int, **kwargs) -> str:
    with SessionLocal() as db:
        user = db.get(User, user_id)
        subject = SimpleNamespace(id=user_id, password_hash=user.password_hash if user else "")
    return create_access_token(subject, **kwargs)
