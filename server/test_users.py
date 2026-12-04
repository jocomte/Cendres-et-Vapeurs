import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import bcrypt
import mysql.connector

import main
import users


class FakeCursor:
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error
        self.query = None
        self.params = None
        self.closed = False

    def execute(self, query, params=None):
        self.query = query
        self.params = params
        if self.error:
            raise self.error

    def fetchone(self):
        return self.result

    def close(self):
        self.closed = True


class FakeConnection:
    def __init__(self, cursor):
        self.fake_cursor = cursor
        self.committed = False
        self.closed = False

    def cursor(self, dictionary=False):
        return self.fake_cursor

    def commit(self):
        self.committed = True

    def close(self):
        self.closed = True


class UsersStorageTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.old_db = users.DB
        self.old_host = users.MYSQL_HOST
        users.DB = Path(self.temp_dir.name) / "users.json"

    def tearDown(self):
        users.DB = self.old_db
        users.MYSQL_HOST = self.old_host
        self.temp_dir.cleanup()

    def test_json_mode_still_creates_checks_and_deletes_accounts(self):
        users.MYSQL_HOST = ""
        user = users.create("Test User", "test@example.com", "StrongPass1")

        self.assertEqual(users.find("test@example.com"), user)
        self.assertTrue(users.check_password(user, "StrongPass1"))
        self.assertFalse(users.check_password(user, "wrong-password"))

        users.delete("test@example.com")
        self.assertIsNone(users.find("test@example.com"))

    def test_mysql_reads_seeded_bcrypt_hash_and_returns_database_role(self):
        users.MYSQL_HOST = "127.0.0.1"
        password_hash = bcrypt.hashpw(b"StrongPass1", bcrypt.gensalt()).decode("ascii")
        result = {
            "name": "Test Editor",
            "email": "editor@example.com",
            "password_hash": password_hash,
            "role": "editor",
        }
        cursor = FakeCursor(result=result)
        connection = FakeConnection(cursor)

        with patch.object(users.mysql.connector, "connect", return_value=connection):
            user = users.find("editor@example.com")

        self.assertEqual(user["role"], "editor")
        self.assertTrue(users.check_password(user, "StrongPass1"))
        self.assertFalse(users.check_password(user, "wrong-password"))
        self.assertIn("JOIN roles", cursor.query)
        self.assertTrue(connection.closed)

    def test_mysql_registration_stores_a_verifiable_scrypt_hash(self):
        users.MYSQL_HOST = "127.0.0.1"
        cursor = FakeCursor()
        connection = FakeConnection(cursor)

        with patch.object(users.mysql.connector, "connect", return_value=connection):
            user = users.create("Test User", "test@example.com", "StrongPass1")

        self.assertTrue(user["password_hash"].startswith("scrypt$"))
        self.assertTrue(users.check_password(user, "StrongPass1"))
        self.assertFalse(users.check_password(user, "wrong-password"))
        self.assertIn("INSERT INTO users", cursor.query)
        self.assertTrue(connection.committed)
        self.assertTrue(connection.closed)

    def test_migration_imports_existing_admin_accounts_without_plaintext_passwords(self):
        users.MYSQL_HOST = "127.0.0.1"
        salt = "a1" * 16
        password = "StrongPass1"
        digest = users._hash(password, bytes.fromhex(salt))
        users.DB.write_text(
            json.dumps(
                {
                    "admin@example.com": {
                        "name": "Admin",
                        "role": "admin",
                        "salt": salt,
                        "hash": digest,
                    }
                }
            ),
            encoding="utf-8",
        )
        cursor = FakeCursor()
        connection = FakeConnection(cursor)

        with patch.object(users.mysql.connector, "connect", return_value=connection):
            migrated = users.migrate_json_users()

        self.assertEqual(migrated, 1)
        self.assertEqual(cursor.params[3], 4)
        self.assertTrue(cursor.params[2].startswith("scrypt$"))
        self.assertNotIn(password, cursor.params[2])
        self.assertTrue(connection.committed)

    def test_configured_admin_is_provisioned_with_admin_role_in_mysql(self):
        users.MYSQL_HOST = "127.0.0.1"
        find_connection = FakeConnection(FakeCursor(result=None))
        upsert_cursor = FakeCursor()
        write_connection = FakeConnection(upsert_cursor)

        with patch.object(
            users.mysql.connector,
            "connect",
            side_effect=[find_connection, write_connection],
        ):
            users.ensure_admin("admin@example.com", "Admin", "StrongPass1")

        self.assertIn("role_id = 4", upsert_cursor.query)
        self.assertTrue(users.check_password({"password_hash": upsert_cursor.params[2]}, "StrongPass1"))
        self.assertTrue(write_connection.committed)

    def test_mysql_duplicate_email_is_reported_as_existing_account(self):
        users.MYSQL_HOST = "127.0.0.1"
        duplicate = mysql.connector.IntegrityError(errno=1062, msg="Duplicate entry")
        cursor = FakeCursor(error=duplicate)
        connection = FakeConnection(cursor)

        with patch.object(users.mysql.connector, "connect", return_value=connection):
            with self.assertRaises(ValueError):
                users.create("Test User", "test@example.com", "StrongPass1")

        self.assertTrue(connection.closed)

    def test_registration_rejects_names_that_become_blank_after_trimming(self):
        body = main.RegisterIn(name="  ", email="test@example.com", password="StrongPass1")

        with self.assertRaises(main.HTTPException) as error:
            main.register(body)

        self.assertEqual(error.exception.status_code, 422)


if __name__ == "__main__":
    unittest.main()
