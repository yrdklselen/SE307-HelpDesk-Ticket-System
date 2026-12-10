
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

import database

from src.users import (
    create_user,
    get_user_by_id,
    get_user_by_username,
    authenticate_user,
    deactivate_user
)

from werkzeug.security import check_password_hash


class TestUsers(unittest.TestCase):

    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)

        db_path = Path(temp_dir.name) / "test.db"

        patcher = patch("database.DB_PATH", db_path)
        patcher.start()
        self.addCleanup(patcher.stop)

        database.init_db()

        self.username = "test_user"
        self.password = "TestPassword123"
        self.role = "requester"

    def create_test_user(self):
        return create_user(
            self.username,
            self.password,
            self.role
        )

    def test_create_user(self):
        user_id = self.create_test_user()
        user = get_user_by_id(user_id)

        self.assertIsNotNone(user)
        self.assertEqual(user["username"], self.username)
        self.assertEqual(user["role"], self.role)
        self.assertEqual(user["is_active"], 1)

    def test_password_is_hashed(self):
        user_id = self.create_test_user()
        connection = database.get_connection()

        try:
            user = connection.execute("""
                SELECT password_hash FROM users
                WHERE id = ?
            """, (user_id,)).fetchone()

            password_hash = user["password_hash"]

            self.assertNotEqual(
                password_hash,
                self.password
            )

            self.assertTrue(
                check_password_hash(
                    password_hash,
                    self.password
                )
            )

        finally:
            connection.close()

    def test_empty_username(self):
        with self.assertRaises(ValueError):
            create_user("   ", self.password, self.role)

    def test_short_password(self):
        with self.assertRaises(ValueError):
            create_user(self.username, "123", self.role)

    def test_invalid_role(self):
        with self.assertRaises(ValueError):
            create_user(
                self.username,
                self.password,
                "manager"
            )

    def test_duplicate_username(self):
        self.create_test_user()

        with self.assertRaises(ValueError):
            self.create_test_user()

    def test_get_user_by_id(self):
        user_id = self.create_test_user()
        user = get_user_by_id(user_id)

        self.assertEqual(user["id"], user_id)
        self.assertEqual(user["username"], self.username)
        self.assertNotIn("password_hash", user.keys())

    def test_get_nonexistent_user_by_id(self):
        self.assertIsNone(get_user_by_id(999))

    def test_get_user_by_username(self):
        user_id = self.create_test_user()
        user = get_user_by_username(self.username)

        self.assertIsNotNone(user)
        self.assertEqual(user["id"], user_id)
        self.assertNotIn("password_hash", user.keys())

    def test_get_nonexistent_username(self):
        self.assertIsNone(
            get_user_by_username("unknown_user")
        )

    def test_username_whitespace(self):
        user_id = create_user(
            "  test_user  ",
            self.password,
            self.role
        )

        user = get_user_by_username("  test_user  ")

        self.assertEqual(user["id"], user_id)
        self.assertEqual(user["username"], "test_user")

    def test_authenticate_valid_user(self):
        user_id = self.create_test_user()

        user = authenticate_user(
            self.username,
            self.password
        )

        self.assertIsNotNone(user)
        self.assertEqual(user["id"], user_id)
        self.assertEqual(user["role"], self.role)
        self.assertNotIn("password_hash", user)

    def test_authenticate_wrong_password(self):
        self.create_test_user()

        self.assertIsNone(
            authenticate_user(
                self.username,
                "WrongPassword123"
            )
        )

    def test_authenticate_unknown_user(self):
        self.assertIsNone(
            authenticate_user(
                "unknown_user",
                self.password
            )
        )

    def test_authenticate_empty_credentials(self):
        self.assertIsNone(
            authenticate_user("", self.password)
        )

        self.assertIsNone(
            authenticate_user(self.username, "")
        )

    def test_deactivate_user(self):
        user_id = self.create_test_user()

        self.assertTrue(deactivate_user(user_id))

        user = get_user_by_id(user_id)

        self.assertEqual(user["is_active"], 0)

    def test_inactive_user_cannot_login(self):
        user_id = self.create_test_user()

        deactivate_user(user_id)

        self.assertIsNone(
            authenticate_user(
                self.username,
                self.password
            )
        )

    def test_deactivate_already_inactive_user(self):
        user_id = self.create_test_user()

        deactivate_user(user_id)

        self.assertFalse(deactivate_user(user_id))

    def test_deactivate_nonexistent_user(self):
        self.assertFalse(deactivate_user(999))


if __name__ == "__main__":
    unittest.main()
