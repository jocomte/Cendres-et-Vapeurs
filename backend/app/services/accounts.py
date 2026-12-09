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


def create_user(db: Session, name: str, email: str, password: str, role: str = "user") -> User:
    """Crée un compte avec un hash scrypt salé (lisible aussi par le serveur de mamad)."""
    user = User(display_name=name, email=normalize_email(email), password_hash=hash_password(password),
                role_id=ROLE_ID[role])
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


def remove_account(db: Session, user: User) -> str:
    """Suppression d'un compte par un administrateur, en une transaction.

    - Commandes en attente (troc non tranché) : annulées, le stock revient en réserve.
    - Panier en cours : vidé et supprimé.
    - Sans commande passée : le compte est supprimé (likes, notes de quart, codes 2FA… suivent en cascade).
    - Avec des commandes : la base interdit de les effacer (historique comptable, clé étrangère RESTRICT).
      Le compte est alors ANONYMISÉ et désactivé : nom et adresse effacés, mot de passe inutilisable,
      connexion impossible. Les factures restent, au nom de « Citoyen effacé ».
    Renvoie "deleted" ou "anonymized".
    """
    import secrets

    from sqlalchemy import delete, func

    from app.models import Order, ProductLike, TwoFactorSession
    from app.services import shop

    try:
        for order in db.scalars(select(Order).where(Order.user_id == user.id, Order.status == "pending")):
            shop.cancel_order(db, order)
        for cart in db.scalars(select(Order).where(Order.user_id == user.id, Order.status == "cart")):
            db.delete(cart)  # ses lignes partent en cascade
        db.flush()  # le panier doit disparaître AVANT le compte (clé étrangère RESTRICT)

        billed = db.scalar(select(func.count()).select_from(Order).where(Order.user_id == user.id))
        if billed:
            user.display_name = f"Citoyen effacé n°{user.id}"
            user.email = f"efface-{user.id}@invalid.local"  # libère l'adresse pour une nouvelle inscription
            user.password_hash = hash_password(secrets.token_urlsafe(32))
            user.is_active = False
            db.execute(delete(TwoFactorSession).where(TwoFactorSession.user_id == user.id))
            db.execute(delete(ProductLike).where(ProductLike.user_id == user.id))
            mode = "anonymized"
        else:
            db.delete(user)
            mode = "deleted"
        db.commit()
    except Exception:
        db.rollback()
        raise
    return mode
