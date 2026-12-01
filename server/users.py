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


def find(email: str) -> dict | None:
    if not _mysql_enabled():
        return _load().get(email)

    connection = _connect()
    try:
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute(
                """
                SELECT u.display_name AS name, u.email, u.password_hash, r.code AS role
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

    salt = os.urandom(16)
    password_hash = f"scrypt${salt.hex()}${_hash(password, salt)}"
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
