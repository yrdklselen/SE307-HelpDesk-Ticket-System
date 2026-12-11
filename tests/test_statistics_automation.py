import tempfile
import unittest
from pathlib import Path

from src.export import export_tickets_to_csv, tickets_to_csv_string
from src.priority import calculate_priority
from src.statistics import calculate_ticket_statistics


class TestStatisticsAndAutomation(unittest.TestCase):
    def test_priority_critical_and_high(self):
        self.assertEqual(calculate_priority({"title": "Server outage", "description": "Down"}), "Critical")
        self.assertEqual(calculate_priority({"title": "Login error", "description": "Failed"}), "High")
        self.assertEqual(calculate_priority({"title": "Minor typo", "description": "Label text"}), "Low")

    def test_statistics_calculations(self):
        sample = [
            {
                "id": 1,
                "status": "Closed",
                "priority": "High",
                "created_at": "2026-12-09T10:00:00",
                "first_response_at": "2026-12-09T10:30:00",
                "closed_at": "2026-12-09T12:00:00",
            },
            {
                "id": 2,
                "status": "Open",
                "priority": "Low",
                "created_at": "2026-12-09T11:00:00",
            },
        ]
        stats = calculate_ticket_statistics(sample)
        self.assertEqual(stats["total_tickets"], 2)
        self.assertEqual(stats["by_status"]["Closed"], 1)
        self.assertEqual(stats["by_status"]["Open"], 1)
        self.assertEqual(stats["avg_response_minutes"], 30.0)
        self.assertEqual(stats["avg_resolution_minutes"], 120.0)

    def test_csv_export(self):
        rows = [{"id": 10, "title": "Printer issue", "status": "Open", "priority": "Low"}]
        csv_text = tickets_to_csv_string(rows, fields=["id", "title", "status", "priority"])
        self.assertIn("Printer issue", csv_text)

        with tempfile.TemporaryDirectory() as tmp_dir:
            out_file = Path(tmp_dir) / "tickets.csv"
            export_tickets_to_csv(rows, out_file, fields=["id", "title", "status", "priority"])
            self.assertTrue(out_file.exists())


if __name__ == "__main__":
    unittest.main()