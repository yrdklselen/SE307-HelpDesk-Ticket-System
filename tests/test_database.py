
import unittest
import tempfile
import sqlite3
from pathlib import Path
from unittest.mock import patch

import database


class TestDatabase(unittest.TestCase):

    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)

        db_path = Path(temp_dir.name) / "test.db"

        patcher = patch("database.DB_PATH", db_path)
        patcher.start()
        self.addCleanup(patcher.stop)

        database.init_db()

    def test_tables_created(self):
        connection = database.get_connection()

        try:
            cursor = connection.execute("""
                SELECT name FROM sqlite_master
                WHERE type = 'table'
            """)

            tables = {row["name"] for row in cursor.fetchall()}

            expected_tables = {
                "users",
                "tickets",
                "comments",
                "activity_logs"
            }

            self.assertTrue(expected_tables.issubset(tables))

        finally:
            connection.close()

    def test_foreign_keys_enabled(self):
        connection = database.get_connection()

        try:
            result = connection.execute(
                "PRAGMA foreign_keys"
            ).fetchone()[0]

            self.assertEqual(result, 1)

        finally:
            connection.close()

    def test_invalid_foreign_key(self):
        connection = database.get_connection()

        try:
            with self.assertRaises(sqlite3.IntegrityError) as error:
                connection.execute("""
                    INSERT INTO tickets (
                        title, description, category,
                        priority, created_by,
                        created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    "Test ticket",
                    "Test description",
                    "software",
                    "medium",
                    999,
                    "2026-12-10",
                    "2026-12-10"
                ))

            self.assertEqual(
                error.exception.sqlite_errorcode,
                sqlite3.SQLITE_CONSTRAINT_FOREIGNKEY
            )

        finally:
            connection.rollback()
            connection.close()

    def test_duplicate_username(self):
        connection = database.get_connection()

        try:
            query = """
                INSERT INTO users (
                    username, password_hash, role, created_at
                )
                VALUES (?, ?, ?, ?)
            """

            user_data = (
                "test_user",
                "dummy_hash",
                "requester",
                "2026-12-10"
            )

            connection.execute(query, user_data)

            with self.assertRaises(sqlite3.IntegrityError) as error:
                connection.execute(query, user_data)

            self.assertEqual(
                error.exception.sqlite_errorcode,
                sqlite3.SQLITE_CONSTRAINT_UNIQUE
            )

        finally:
            connection.rollback()
            connection.close()

    def test_invalid_user_role(self):
        connection = database.get_connection()

        try:
            with self.assertRaises(sqlite3.IntegrityError) as error:
                connection.execute("""
                    INSERT INTO users (
                        username, password_hash, role, created_at
                    )
                    VALUES (?, ?, ?, ?)
                """, (
                    "invalid_role_user",
                    "dummy_hash",
                    "manager",
                    "2026-12-10"
                ))

            self.assertEqual(
                error.exception.sqlite_errorcode,
                sqlite3.SQLITE_CONSTRAINT_CHECK
            )

        finally:
            connection.rollback()
            connection.close()

    def test_default_user_values(self):
        connection = database.get_connection()

        try:
            cursor = connection.execute("""
                INSERT INTO users (
                    username, password_hash, role, created_at
                )
                VALUES (?, ?, ?, ?)
            """, (
                "default_user",
                "dummy_hash",
                "requester",
                "2026-12-10"
            ))

            user_id = cursor.lastrowid

            user = connection.execute("""
                SELECT is_active FROM users
                WHERE id = ?
            """, (user_id,)).fetchone()

            self.assertEqual(user["is_active"], 1)

        finally:
            connection.rollback()
            connection.close()


if __name__ == "__main__":
    unittest.main()
