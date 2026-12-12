"""QA tests for automatic priority, statistics and CSV generation.

Expected values are calculated by hand in the comments, never with the
function under test. Database tests use a temporary SQLite file.
"""
import csv
import io
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import database
from src.export import DEFAULT_FIELDS, export_tickets_to_csv, tickets_to_csv_string
from src.priority import CRITICAL_KEYWORDS, HIGH_KEYWORDS, calculate_priority
from src.statistics import calculate_ticket_statistics
from src.tickets import create_ticket, get_ticket_by_id
from src.users import create_user

NOW = datetime(2026, 12, 10, 12, 0, 0, tzinfo=timezone.utc)


def priority_of(title, description="", **extra):
    return calculate_priority({"title": title, "description": description, **extra}, now=NOW)


class TestPriorityKeywords(unittest.TestCase):

    def test_every_critical_keyword(self):
        for keyword in CRITICAL_KEYWORDS:
            with self.subTest(keyword=keyword):
                self.assertEqual(priority_of(f"Problem: {keyword}"), "Critical")

    def test_every_high_keyword(self):
        for keyword in HIGH_KEYWORDS:
            with self.subTest(keyword=keyword):
                self.assertEqual(priority_of(f"Problem: {keyword}"), "High")

    def test_keyword_in_description_only(self):
        self.assertEqual(priority_of("Printer", "The print job failed"), "High")

    def test_english_keywords_ignore_case(self):
        self.assertEqual(priority_of("SERVER DOWN"), "Critical")
        self.assertEqual(priority_of("Security Breach"), "Critical")
        self.assertEqual(priority_of("LOGIN ERROR"), "High")
        self.assertEqual(priority_of("Urgent"), "High")

    def test_turkish_keywords_in_capital_letters(self):
        # Regression: str.lower() turns "İ" into "i" + a combining dot and "I" into
        # "i" (not "ı"), so capitalised Turkish keywords were not recognised.
        cases = {
            "Sunucu ÇÖKTÜ": "Critical",
            "GÜVENLİK açığı": "Critical",
            "VERİ KAYBI oluştu": "Critical",
            "ACİL destek": "High",
            "Yazıcı ÇALIŞMIYOR": "High",
            "HATA mesajı": "High",
        }
        for title, expected in cases.items():
            with self.subTest(title=title):
                self.assertEqual(priority_of(title), expected)

    def test_turkish_keywords_title_case(self):
        self.assertEqual(priority_of("Güvenlik uyarısı"), "Critical")
        self.assertEqual(priority_of("Veri Kaybı"), "Critical")
        self.assertEqual(priority_of("Acil"), "High")
        self.assertEqual(priority_of("Çalışmıyor"), "High")

    def test_english_capital_i_still_matches(self):
        # The Turkish fix must not break English words that contain a capital I.
        self.assertEqual(priority_of("LOGIN FAILED"), "High")
        self.assertEqual(priority_of("SECURITY INCIDENT"), "Critical")

    def test_critical_wins_over_high(self):
        self.assertEqual(priority_of("Urgent: error after outage"), "Critical")
        self.assertEqual(priority_of("acil", "veri kaybı"), "Critical")

    def test_high_keyword_wins_over_age(self):
        old = (NOW - timedelta(hours=30)).isoformat()  # age alone would give Medium
        self.assertEqual(priority_of("Login error", created_at=old), "High")

    def test_no_keyword_is_low(self):
        self.assertEqual(priority_of("New mouse request", "Please order a mouse"), "Low")

    def test_missing_optional_fields(self):
        self.assertEqual(calculate_priority({}, now=NOW), "Low")
        self.assertEqual(calculate_priority({"title": None, "description": None, "category": None},
                                            now=NOW), "Low")


class TestPriorityAgeThresholds(unittest.TestCase):

    def at_age(self, delta):
        return priority_of("Mouse request", created_at=(NOW - delta).isoformat())

    def test_boundaries(self):
        self.assertEqual(self.at_age(timedelta(hours=24) - timedelta(seconds=1)), "Low")
        self.assertEqual(self.at_age(timedelta(hours=24)), "Medium")
        self.assertEqual(self.at_age(timedelta(hours=48) - timedelta(seconds=1)), "Medium")
        self.assertEqual(self.at_age(timedelta(hours=48)), "High")
        self.assertEqual(self.at_age(timedelta(days=10)), "High")

    def test_new_and_future_tickets_are_low(self):
        self.assertEqual(self.at_age(timedelta(0)), "Low")
        self.assertEqual(self.at_age(timedelta(hours=-5)), "Low")

    def test_timezone_aware_and_naive_timestamps(self):
        # 2026-12-09T15:00:00+03:00 is 12:00 UTC: exactly 24 h before NOW.
        self.assertEqual(priority_of("x", created_at="2026-12-09T15:00:00+03:00"), "Medium")
        # Naive timestamps are treated as UTC: 2026-12-08T12:00:00 is exactly 48 h before.
        self.assertEqual(priority_of("x", created_at="2026-12-08T12:00:00"), "High")
        self.assertEqual(priority_of("x", created_at="2026-12-08T12:00:00Z"), "High")
        self.assertEqual(priority_of("x", created_at=datetime(2026, 12, 9, 12, 0)), "Medium")

    def test_invalid_timestamps_are_ignored(self):
        for value in ("not-a-date", "2026-13-45", "", "   ", 12345):
            with self.subTest(value=value):
                self.assertEqual(priority_of("Mouse", created_at=value), "Low")


class TestPriorityOnTicketCreation(unittest.TestCase):

    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        db_patch = patch.object(database, "DB_PATH", Path(temp_dir.name) / "qa.db")
        db_patch.start()
        self.addCleanup(db_patch.stop)
        database.init_db()
        self.user = create_user("qa_requester", "Password123!", "requester")

    def test_capital_turkish_keyword_is_stored_lowercase(self):
        ticket_id = create_ticket(self.user, "VERİ KAYBI", "Dosyalar silindi", "software")
        self.assertEqual(get_ticket_by_id(ticket_id)["priority"], "critical")

    def test_automatic_priority_values_match_schema(self):
        cases = {"Network outage": "critical", "Login error": "high", "New keyboard": "low"}
        for title, expected in cases.items():
            with self.subTest(title=title):
                ticket_id = create_ticket(self.user, title, "Details", "other")
                self.assertEqual(get_ticket_by_id(ticket_id)["priority"], expected)


class TestStatisticsAccuracy(unittest.TestCase):

    def test_single_ticket(self):
        stats = calculate_ticket_statistics([{
            "status": "closed", "priority": "high",
            "created_at": "2026-12-01T10:00:00+00:00",
            "first_response_at": "2026-12-01T10:45:00+00:00",   # 45 min
            "closed_at": "2026-12-01T13:30:00+00:00",           # 210 min
        }])
        self.assertEqual(stats["total_tickets"], 1)
        self.assertEqual(stats["by_status"], {"closed": 1})
        self.assertEqual(stats["by_priority"], {"high": 1})
        self.assertEqual(stats["avg_response_minutes"], 45.0)
        self.assertEqual(stats["avg_resolution_minutes"], 210.0)

    def test_multiple_tickets_distribution_and_averages(self):
        tickets = [
            # response 30 min, resolved after 120 min
            {"status": "closed", "priority": "low", "created_at": "2026-12-01T08:00:00+00:00",
             "first_response_at": "2026-12-01T08:30:00+00:00", "closed_at": "2026-12-01T10:00:00+00:00"},
            # response 90 min, resolved after 61 min
            {"status": "closed", "priority": "high", "created_at": "2026-12-01T09:00:00+00:00",
             "first_response_at": "2026-12-01T10:30:00+00:00", "closed_at": "2026-12-01T10:01:00+00:00"},
            # response 0 min (same instant), still open
            {"status": "in_progress", "priority": "high", "created_at": "2026-12-01T11:00:00+00:00",
             "first_response_at": "2026-12-01T11:00:00+00:00", "closed_at": None},
            # no response yet
            {"status": "open", "priority": "critical", "created_at": "2026-12-01T12:00:00+00:00",
             "first_response_at": None, "closed_at": None},
        ]
        stats = calculate_ticket_statistics(tickets)
        self.assertEqual(stats["total_tickets"], 4)
        self.assertEqual(stats["by_status"], {"closed": 2, "in_progress": 1, "open": 1})
        self.assertEqual(stats["by_priority"], {"low": 1, "high": 2, "critical": 1})
        self.assertEqual(stats["avg_response_minutes"], 40.0)     # (30 + 90 + 0) / 3
        self.assertEqual(stats["avg_resolution_minutes"], 90.5)   # (120 + 61) / 2

    def test_rounding_to_two_decimals(self):
        base = "2026-12-01T10:00:00+00:00"
        tickets = [
            {"status": "open", "created_at": base, "first_response_at": "2026-12-01T10:10:00+00:00"},
            {"status": "open", "created_at": base, "first_response_at": "2026-12-01T10:10:00+00:00"},
            {"status": "open", "created_at": base, "first_response_at": "2026-12-01T10:11:00+00:00"},
        ]
        # (10 + 10 + 11) / 3 = 10.333... -> 10.33
        self.assertEqual(calculate_ticket_statistics(tickets)["avg_response_minutes"], 10.33)
        # 90 seconds = 1.5 minutes
        stats = calculate_ticket_statistics([{"status": "open", "created_at": base,
                                              "first_response_at": "2026-12-01T10:01:30+00:00"}])
        self.assertEqual(stats["avg_response_minutes"], 1.5)

    def test_reopened_ticket_is_not_resolved(self):
        stats = calculate_ticket_statistics([{
            "status": "open", "created_at": "2026-12-01T10:00:00+00:00",
            "closed_at": "2026-12-01T11:00:00+00:00",  # stale value on a reopened ticket
        }])
        self.assertIsNone(stats["avg_resolution_minutes"])

    def test_negative_durations_are_ignored(self):
        tickets = [
            {"status": "closed", "created_at": "2026-12-01T10:00:00+00:00",
             "first_response_at": "2026-12-01T09:00:00+00:00",   # before creation
             "closed_at": "2026-12-01T09:30:00+00:00"},          # before creation
            {"status": "closed", "created_at": "2026-12-01T10:00:00+00:00",
             "first_response_at": "2026-12-01T10:20:00+00:00",
             "closed_at": "2026-12-01T11:00:00+00:00"},
        ]
        stats = calculate_ticket_statistics(tickets)
        self.assertEqual(stats["avg_response_minutes"], 20.0)
        self.assertEqual(stats["avg_resolution_minutes"], 60.0)

        only_bad = calculate_ticket_statistics(tickets[:1])
        self.assertIsNone(only_bad["avg_response_minutes"])
        self.assertIsNone(only_bad["avg_resolution_minutes"])

    def test_mixed_timezone_formats(self):
        stats = calculate_ticket_statistics([{
            "status": "closed",
            "created_at": "2026-12-01T10:00:00+03:00",          # 07:00 UTC
            "first_response_at": "2026-12-01T07:30:00Z",         # +30 min
            "closed_at": "2026-12-01T08:00:00",                  # naive = UTC, +60 min
        }])
        self.assertEqual(stats["avg_response_minutes"], 30.0)
        self.assertEqual(stats["avg_resolution_minutes"], 60.0)

    def test_invalid_dates_are_skipped(self):
        stats = calculate_ticket_statistics([
            {"status": "closed", "created_at": "yesterday", "first_response_at": "2026-12-01T10:00:00",
             "closed_at": "2026-12-01T11:00:00"},
            {"status": "closed", "created_at": "2026-12-01T10:00:00", "first_response_at": "soon",
             "closed_at": "2026-12-01T10:15:00"},
        ])
        self.assertEqual(stats["total_tickets"], 2)
        self.assertIsNone(stats["avg_response_minutes"])
        self.assertEqual(stats["avg_resolution_minutes"], 15.0)

    def test_sqlite_rows_and_dicts_give_the_same_result(self):
        connection = sqlite3.connect(":memory:")
        connection.row_factory = sqlite3.Row
        connection.execute("CREATE TABLE t (status TEXT, priority TEXT, created_at TEXT, "
                           "first_response_at TEXT, closed_at TEXT)")
        connection.executemany("INSERT INTO t VALUES (?, ?, ?, ?, ?)", [
            ("closed", "low", "2026-12-01T10:00:00+00:00", "2026-12-01T10:05:00+00:00",
             "2026-12-01T10:35:00+00:00"),
            ("open", "medium", "2026-12-01T11:00:00+00:00", None, None),
        ])
        rows = connection.execute("SELECT * FROM t").fetchall()
        connection.close()
        expected = {"total_tickets": 2, "by_status": {"closed": 1, "open": 1},
                    "by_priority": {"low": 1, "medium": 1},
                    "avg_response_minutes": 5.0, "avg_resolution_minutes": 35.0}
        self.assertEqual(calculate_ticket_statistics(rows), expected)
        self.assertEqual(calculate_ticket_statistics([dict(r) for r in rows]), expected)


class TestCsvGeneration(unittest.TestCase):

    def parse(self, text):
        return list(csv.reader(io.StringIO(text)))

    def test_special_characters_round_trip(self):
        ticket = {"id": 7, "title": 'Printer, 2nd floor "HP"',
                  "description": "Line one\nLine two, with comma\nŞifre: çğıöşü İ",
                  "status": "open"}
        fields = ["id", "title", "description", "status"]
        rows = self.parse(tickets_to_csv_string([ticket], fields=fields))
        self.assertEqual(rows[0], fields)
        self.assertEqual(rows[1], ["7", ticket["title"], ticket["description"], "open"])

    def test_missing_and_none_values_are_empty(self):
        rows = self.parse(tickets_to_csv_string([{"id": 1, "assigned_to": None}],
                                                fields=["id", "assigned_to", "closed_at"]))
        self.assertEqual(rows[1], ["1", "", ""])

    def test_column_order_follows_fields(self):
        fields = ["status", "id", "title"]
        rows = self.parse(tickets_to_csv_string([{"id": 1, "title": "A", "status": "open"}], fields=fields))
        self.assertEqual(rows, [fields, ["open", "1", "A"]])
        default = self.parse(tickets_to_csv_string([]))
        self.assertEqual(default, [DEFAULT_FIELDS])

    def test_empty_export_has_header_only(self):
        rows = self.parse(tickets_to_csv_string([], fields=["id", "title"]))
        self.assertEqual(rows, [["id", "title"]])

    def test_file_export_is_utf8_with_bom(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = export_tickets_to_csv([{"id": 1, "title": "Ağ bağlantısı"}],
                                         Path(tmp) / "out.csv", fields=["id", "title"])
            raw = path.read_bytes()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
        self.assertIn("Ağ bağlantısı".encode("utf-8"), raw)


if __name__ == "__main__":
    unittest.main()
