"""Comptes citoyens (table `users`). Équivalent de server/users.py de mamad, en SQLAlchemy."""
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.passwords import hash_password, verify_password
from app.core.roles import ROLE_ID
from app.models import User

logger = logging.getLogger("cendres")


def normalize_email(email: str) -> str:
    return email.strip().lower()


def find_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == normalize_email(email)))


def create_user(db: Session, name: str, email: str, password: str, role: str = "user",
                active: bool = True) -> User:
    """Crée un compte avec un hash scrypt salé (lisible aussi par le serveur de mamad).
    active=False : inscription en attente, activée quand le code reçu par e-mail est validé."""
    user = User(display_name=name, email=normalize_email(email), password_hash=hash_password(password),
                role_id=ROLE_ID[role], is_active=active)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def ensure_admin(db: Session) -> None:
    """Provisionne l'administrateur défini dans .env (ADMIN_EMAIL / ADMIN_PASSWORD), sans stockage en clair."""
    s = get_settings()
    email = normalize_email(s.admin_email)
    if not email or not s.admin_password:
        return
    name = s.admin_name.strip() or email.split("@")[0]
    user = find_by_email(db, email)
    if user is None:
        create_user(db, name, email, s.admin_password, role="admin")
    else:
        if not verify_password(s.admin_password, user.password_hash):
            user.password_hash = hash_password(s.admin_password)
        user.display_name = name
        user.role_id = ROLE_ID["admin"]
        user.is_active = True
        db.commit()
    logger.info("Compte administrateur provisionné : %s", email)
