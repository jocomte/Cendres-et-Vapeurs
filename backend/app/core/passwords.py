"""Hachage des mots de passe, compatible avec les comptes existants :
- comptes de démonstration du seed MySQL : bcrypt (`$2a$...`) ;
- comptes créés par le serveur de mamad ou par cette API : `scrypt$<sel hex>$<empreinte hex>`.
"""
import hashlib
import hmac
import os

import bcrypt


def _scrypt(password: str, salt: bytes) -> str:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1).hex()


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    return f"scrypt${salt.hex()}${_scrypt(password, salt)}"


def verify_password(password: str, stored: str | None) -> bool:
    if not stored:
        return False
    if stored.startswith("$2"):
        try:
            return bcrypt.checkpw(password.encode(), stored.encode("ascii"))
        except (UnicodeEncodeError, ValueError):
            return False
    try:
        scheme, salt_hex, digest = stored.split("$", 2)
        if scheme != "scrypt":
            return False
        return hmac.compare_digest(digest, _scrypt(password, bytes.fromhex(salt_hex)))
    except ValueError:
        return False


def password_problem(password: str) -> str | None:
    """Même règle que le front : 8 caractères min., au moins une lettre et un chiffre."""
    if len(password) < 8:
        return "mot de passe trop court (8 caractères minimum)."
    if not any(c.isalpha() for c in password) or not any(c.isdigit() for c in password):
        return "le mot de passe doit contenir au moins une lettre et un chiffre."
    return None
