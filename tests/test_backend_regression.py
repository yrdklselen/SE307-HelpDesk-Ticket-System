import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import database
import seed_data
from src.activity_log import _insert_log, get_logs_by_ticket
from src.export import tickets_to_csv_string
from src.statistics import calculate_ticket_statistics
from src.tickets import create_ticket, get_all_tickets
from src.users import create_user


class TempDatabaseTestCase(unittest.TestCase):
    """Her test gecici bir SQLite dosyasi kullanir; gercek veritabanina dokunulmaz."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        db_patch = patch.object(database, "DB_PATH", Path(self.temp_dir.name) / "test.db")
        db_patch.start()
        self.addCleanup(db_patch.stop)
        database.init_db()


class TestActivityLogTransaction(TempDatabaseTestCase):

    def test_insert_log_does_not_commit_callers_connection(self):
        requester_id = create_user("log_requester", "TestPass123!", "requester")
        ticket_id = create_ticket(requester_id, "Printer", "Printer jam", "hardware", "low")

        connection = database.get_connection()
        try:
            _insert_log(connection, ticket_id, requester_id, "comment_added", new_value="x")
            connection.rollback()  # caller decides: rollback must undo the log
        finally:
            connection.close()

        actions = [log["action"] for log in get_logs_by_ticket(ticket_id)]
        self.assertEqual(actions, ["ticket_created"])

    def test_insert_log_rejects_unknown_action(self):
        connection = database.get_connection()
        try:
            with self.assertRaises(ValueError):
                _insert_log(connection, 1, 1, "deleted")
        finally:
            connection.close()


class TestStatisticsWithDatabaseValues(TempDatabaseTestCase):

    def test_empty_dataset(self):
        stats = calculate_ticket_statistics([])
        self.assertEqual(stats["total_tickets"], 0)
        self.assertEqual(stats["by_status"], {})
        self.assertIsNone(stats["avg_response_minutes"])
        self.assertIsNone(stats["avg_resolution_minutes"])

    def test_lowercase_values_and_mixed_timezones(self):
        sample = [
            {"status": "closed", "priority": "high",
             "created_at": "2026-12-09T10:00:00+00:00",
             "first_response_at": "2026-12-09T10:30:00",  # naive -> UTC
             "closed_at": "2026-12-09T12:00:00Z"},
            {"status": "in_progress", "priority": "critical",
             "created_at": "2026-12-09T10:00:00+00:00",
             "first_response_at": "2026-12-09T10:10:00+00:00"},
        ]
        stats = calculate_ticket_statistics(sample)
        self.assertEqual(stats["by_status"], {"closed": 1, "in_progress": 1})
        self.assertEqual(stats["by_priority"], {"high": 1, "critical": 1})
        self.assertEqual(stats["avg_response_minutes"], 20.0)
        self.assertEqual(stats["avg_resolution_minutes"], 120.0)

    def test_updated_at_is_not_treated_as_first_response(self):
        sample = [{"status": "in_progress", "priority": "low",
                   "created_at": "2026-12-09T10:00:00+00:00",
                   "updated_at": "2026-12-09T11:00:00+00:00",
                   "first_response_at": None}]
        self.assertIsNone(calculate_ticket_statistics(sample)["avg_response_minutes"])

    def test_sqlite_rows_are_supported(self):
        requester_id = create_user("stats_requester", "TestPass123!", "requester")
        create_ticket(requester_id, "VPN", "VPN drops", "network", "medium")
        rows = get_all_tickets()

        stats = calculate_ticket_statistics(rows)
        self.assertEqual(stats["total_tickets"], 1)
        self.assertEqual(stats["by_status"], {"open": 1})
        self.assertIsNone(stats["avg_response_minutes"])

        csv_text = tickets_to_csv_string(rows)
        self.assertIn("VPN", csv_text)


class TestDemoSeedData(TempDatabaseTestCase):

    def _count(self, sql):
        connection = database.get_connection()
        try:
            return connection.execute(sql).fetchone()[0]
        finally:
            connection.close()

    def _snapshot(self):
        return {
            "users": self._count("SELECT COUNT(*) FROM users"),
            "tickets": self._count("SELECT COUNT(*) FROM tickets"),
            "comments": self._count("SELECT COUNT(*) FROM comments"),
            "logs": self._count("SELECT COUNT(*) FROM activity_logs"),
            "open": self._count("SELECT COUNT(*) FROM tickets WHERE status = 'open'"),
            "in_progress": self._count("SELECT COUNT(*) FROM tickets WHERE status = 'in_progress'"),
            "closed": self._count("SELECT COUNT(*) FROM tickets WHERE status = 'closed'"),
        }

    def test_seed_counts_and_idempotency(self):
        expected = {"users": 6, "tickets": 10, "comments": 8, "logs": 34,
                    "open": 4, "in_progress": 3, "closed": 3}

        with contextlib.redirect_stdout(io.StringIO()):
            seed_data.seed()
        self.assertEqual(self._snapshot(), expected)

        with contextlib.redirect_stdout(io.StringIO()):
            seed_data.seed()  # second run must not duplicate anything
        self.assertEqual(self._snapshot(), expected)


if __name__ == "__main__":
    unittest.main()
