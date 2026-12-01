"""Comptes des citoyens.

Stockés dans server/users.json pour la démo (fichier non committé).
⚠ À remplacer par la table PostgreSQL du back de l'équipe : les fonctions
create / find / check_password gardent la même signature.

Les mots de passe ne sont JAMAIS stockés en clair : on garde un hash scrypt
salé (bibliothèque standard Python, aucun paquet en plus).
"""
import hashlib
import hmac
import json
import os
import threading
from pathlib import Path


DB = Path(__file__).with_name("users.json")
_lock = threading.Lock()


def _load() -> dict:
    if not DB.exists():
        return {}
    return json.loads(DB.read_text(encoding="utf-8"))


def _save(users: dict) -> None:
    DB.write_text(json.dumps(users, ensure_ascii=False, indent=2), encoding="utf-8")


def _hash(password: str, salt: bytes) -> str:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1).hex()


def find(email: str) -> dict | None:
    return _load().get(email)


def create(name: str, email: str, password: str) -> dict:
    """Crée un compte citoyen (toujours rôle « user »)."""
    with _lock:
        users = _load()
        if email in users:
            raise ValueError("exists")
        salt = os.urandom(16)
        user = {
            "name": name,
            "email": email,
            "role": "user",
            "salt": salt.hex(),
            "hash": _hash(password, salt),
        }
        users[email] = user
        _save(users)
        return user


def check_password(user: dict, password: str) -> bool:
    expected = user["hash"]
    actual = _hash(password, bytes.fromhex(user["salt"]))
    return hmac.compare_digest(expected, actual)  # comparaison à temps constant


def delete(email: str) -> None:
    with _lock:
        users = _load()
        if users.pop(email, None) is not None:
            _save(users)
