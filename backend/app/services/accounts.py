"""Comptes citoyens (table `users`). Équivalent de server/users.py de mamad, en SQLAlchemy."""
import logging
import unicodedata

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.passwords import hash_password, verify_password
from app.core.roles import ROLE_ID
from app.models import User

logger = logging.getLogger("cendres")


def normalize_email(email: str) -> str:
    return email.strip().lower()


# Noms qui signent des entrées du journal ou désignent l'équipe : un compte ne peut pas les prendre,
# sinon « Moniteur » publierait de fausses alertes rouges.
RESERVED_NAMES = {"moniteur", "bureau de poste", "systeme", "administrateur", "admin", "administration",
                  "guilde", "la guilde", "comptoir", "le comptoir", "conseil", "grand conseil", "visiteur anonyme",
                  "inconnu", "citoyen efface"}
RESERVED_WORDS = ("alerte", "moniteur")


def _fold(text: str) -> str:
    """Minuscules, sans accents ni espaces superflus : « Système » et « systeme » se valent."""
    flat = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return " ".join(flat.lower().split())


def name_problem(name: str) -> str | None:
    folded = _fold(name)
    if folded in RESERVED_NAMES or any(word in folded for word in RESERVED_WORDS):
        return "ce nom est réservé, choisissez-en un autre."
    return None


def find_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == normalize_email(email)))


def create_user(db: Session, name: str, email: str, password: str | None = None, role: str = "user",
                active: bool = True, password_hash: str | None = None) -> User:
    """Crée un compte avec un hash scrypt salé (lisible aussi par le serveur de mamad).
    `password_hash` : hash déjà calculé (sinon calculé depuis `password`).
    active=False : inscription en attente, activée quand le code reçu par e-mail est validé."""
    user = User(display_name=name, email=normalize_email(email), password_hash=password_hash or hash_password(password),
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
