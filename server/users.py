"""Comptes citoyens, stockés dans MySQL ou dans users.json en mode démo."""
import hashlib
import hmac
import json
import os
import threading
from pathlib import Path

import bcrypt
import mysql.connector

from config import MYSQL_DATABASE, MYSQL_HOST, MYSQL_PASSWORD, MYSQL_PORT, MYSQL_USER


DB = Path(__file__).with_name("users.json")
_lock = threading.Lock()


def _mysql_enabled() -> bool:
    return bool(MYSQL_HOST)


def _connect():
    return mysql.connector.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        database=MYSQL_DATABASE,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        connection_timeout=5,
    )


def _load() -> dict:
    if not DB.exists():
        return {}
    return json.loads(DB.read_text(encoding="utf-8"))


def _save(users: dict) -> None:
    DB.write_text(json.dumps(users, ensure_ascii=False, indent=2), encoding="utf-8")


def _hash(password: str, salt: bytes) -> str:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1).hex()


def _scrypt_hash(password: str) -> str:
    salt = os.urandom(16)
    return f"scrypt${salt.hex()}${_hash(password, salt)}"


def find(email: str) -> dict | None:
    if not _mysql_enabled():
        return _load().get(email)

    connection = _connect()
    try:
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute(
                """
                SELECT u.id, u.display_name AS name, u.email, u.password_hash, r.code AS role
                FROM users AS u
                JOIN roles AS r ON r.id = u.role_id
                WHERE u.email = %s AND u.is_active = TRUE
                """,
                (email,),
            )
            return cursor.fetchone()
        finally:
            cursor.close()
    finally:
        connection.close()


def create(name: str, email: str, password: str) -> dict:
    """Crée un compte utilisateur avec un hash scrypt non réversible."""
    if not _mysql_enabled():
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

    password_hash = _scrypt_hash(password)
    connection = _connect()
    try:
        cursor = connection.cursor()
        try:
            cursor.execute(
                """
                INSERT INTO users (display_name, email, password_hash, role_id)
                VALUES (%s, %s, %s, 2)
                """,
                (name, email, password_hash),
            )
            connection.commit()
        except mysql.connector.IntegrityError as exc:
            if exc.errno == 1062:
                raise ValueError("exists") from exc
            raise
        finally:
            cursor.close()
    finally:
        connection.close()
    return {"name": name, "email": email, "role": "user", "password_hash": password_hash}


def migrate_json_users() -> int:
    """Importe les comptes JSON dans MySQL sans écraser les comptes existants."""
    if not _mysql_enabled() or not DB.exists():
        return 0

    records = _load()
    if not records:
        return 0

    role_ids = {"invite": 1, "user": 2, "editor": 3, "admin": 4}
    connection = _connect()
    try:
        cursor = connection.cursor()
        try:
            for email, user in records.items():
                role = user.get("role", "user")
                if role not in role_ids:
                    raise ValueError(f"Rôle JSON inconnu pour {email}: {role}")

                password_hash = user.get("password_hash")
                if not password_hash:
                    salt = user.get("salt")
                    digest = user.get("hash")
                    if not salt or not digest:
                        raise ValueError(f"Hash JSON manquant pour {email}")
                    password_hash = f"scrypt${salt}${digest}"

                cursor.execute(
                    """
                    INSERT INTO users (display_name, email, password_hash, role_id)
                    VALUES (%s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE email = VALUES(email)
                    """,
                    (
                        user["name"].strip(),
                        email.strip().lower(),
                        password_hash,
                        role_ids[role],
                    ),
                )
            connection.commit()
        finally:
            cursor.close()
    finally:
        connection.close()
    return len(records)


def ensure_admin(email: str, name: str, password: str) -> None:
    """Provisionne l'administrateur configuré dans MySQL, sans stockage en clair."""
    email = email.strip().lower()
    if not _mysql_enabled() or not email or not password:
        return

    existing = find(email)
    password_hash = (
        existing["password_hash"]
        if existing and check_password(existing, password)
        else _scrypt_hash(password)
    )
    connection = _connect()
    try:
        cursor = connection.cursor()
        try:
            cursor.execute(
                """
                INSERT INTO users (display_name, email, password_hash, role_id, is_active)
                VALUES (%s, %s, %s, 4, TRUE)
                ON DUPLICATE KEY UPDATE
                    display_name = VALUES(display_name),
                    password_hash = VALUES(password_hash),
                    role_id = 4,
                    is_active = TRUE
                """,
                (name.strip() or email.split("@")[0], email, password_hash),
            )
            connection.commit()
        finally:
            cursor.close()
    finally:
        connection.close()


def check_password(user: dict, password: str) -> bool:
    if "password_hash" in user:
        stored = user["password_hash"]
        if stored.startswith("$2"):
            try:
                return bcrypt.checkpw(password.encode(), stored.encode("ascii"))
            except (UnicodeEncodeError, ValueError):
                return False

        try:
            scheme, salt_hex, digest = stored.split("$", 2)
            if scheme != "scrypt":
                return False
            return hmac.compare_digest(digest, _hash(password, bytes.fromhex(salt_hex)))
        except ValueError:
            return False

    expected = user["hash"]
    actual = _hash(password, bytes.fromhex(user["salt"]))
    return hmac.compare_digest(expected, actual)


def delete(email: str) -> None:
    if not _mysql_enabled():
        with _lock:
            users = _load()
            if users.pop(email, None) is not None:
                _save(users)
        return

    connection = _connect()
    try:
        cursor = connection.cursor()
        try:
            cursor.execute("DELETE FROM users WHERE email = %s", (email,))
            connection.commit()
        finally:
            cursor.close()
    finally:
        connection.close()


def set_password(email: str, password: str) -> None:
    """Remplace le mot de passe d'un compte (toujours stocké sous forme de hash)."""
    if not _mysql_enabled():
        with _lock:
            users = _load()
            if email in users:
                salt = os.urandom(16)
                users[email].update({"salt": salt.hex(), "hash": _hash(password, salt)})
                _save(users)
        return

    connection = _connect()
    try:
        cursor = connection.cursor()
        try:
            cursor.execute("UPDATE users SET password_hash = %s WHERE email = %s", (_scrypt_hash(password), email))
            connection.commit()
        finally:
            cursor.close()
    finally:
        connection.close()


# ---------- Gestion des comptes (dashboard admin) ----------
ROLE_IDS = {"invite": 1, "user": 2, "editor": 3, "admin": 4}


def list_all() -> list[dict]:
    """Tous les comptes actifs, pour l'onglet Utilisateurs du dashboard."""
    if not _mysql_enabled():
        return [
            {"id": u["email"], "display_name": u["name"], "email": u["email"], "role": u.get("role", "user"),
             "two_factor_enabled": True, "last_login_at": None}
            for u in _load().values()
        ]

    connection = _connect()
    try:
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute(
                """
                SELECT u.id, u.display_name, u.email, r.code AS role,
                       u.two_factor_enabled, u.last_login_at
                FROM users AS u
                JOIN roles AS r ON r.id = u.role_id
                WHERE u.is_active = TRUE
                ORDER BY r.level DESC, u.display_name
                """
            )
            rows = cursor.fetchall()
        finally:
            cursor.close()
    finally:
        connection.close()
    for row in rows:  # dates → texte JSON
        if row["last_login_at"] is not None:
            row["last_login_at"] = row["last_login_at"].isoformat()
        row["two_factor_enabled"] = bool(row["two_factor_enabled"])
    return rows


def find_by_id(user_id: str) -> dict | None:
    return next((u for u in list_all() if str(u["id"]) == str(user_id)), None)


def set_role(user_id: str, role: str) -> None:
    if not _mysql_enabled():
        with _lock:
            users = _load()
            if user_id in users:
                users[user_id]["role"] = role
                _save(users)
        return

    connection = _connect()
    try:
        cursor = connection.cursor()
        try:
            cursor.execute("UPDATE users SET role_id = %s WHERE id = %s", (ROLE_IDS[role], int(user_id)))
            connection.commit()
        finally:
            cursor.close()
    finally:
        connection.close()


def touch_login(email: str) -> None:
    """Enregistre la date de dernière connexion (colonne last_login_at)."""
    if not _mysql_enabled():
        return
    connection = _connect()
    try:
        cursor = connection.cursor()
        try:
            cursor.execute("UPDATE users SET last_login_at = NOW() WHERE email = %s", (email,))
            connection.commit()
        finally:
            cursor.close()
    finally:
        connection.close()
