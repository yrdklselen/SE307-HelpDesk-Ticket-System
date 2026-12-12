import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import database
import seed_data
from app import app
from src.comments import add_comment
from src.dashboard import (
    format_minutes, get_dashboard_data, get_recent_activity, get_recent_tickets,
    get_status_chart, get_ticket_summary, percent,
)
from src.statistics import calculate_ticket_statistics
from src.tickets import assign_ticket, create_ticket, update_ticket_status
from src.users import create_user, get_user_by_username

PASSWORD = "Password123!"


class TempDbTestCase(unittest.TestCase):
    """Each test uses its own temporary SQLite database."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        db_patch = patch.object(database, "DB_PATH", Path(self.temp_dir.name) / "test.db")
        db_patch.start()
        self.addCleanup(db_patch.stop)
        database.init_db()
        app.config["TESTING"] = True
        self.client = app.test_client()

    def login(self, username, password=PASSWORD):
        self.client.get("/login")
        with self.client.session_transaction() as sess:
            token = sess["csrf_token"]
        response = self.client.post("/login", data={
            "username": username, "password": password, "csrf_token": token})
        self.assertEqual(response.status_code, 302)


class TestHelperFunctions(unittest.TestCase):
    """Pure functions: no database needed."""

    def test_format_minutes(self):
        self.assertEqual(format_minutes(45), "45 min")
        self.assertEqual(format_minutes(135), "2h 15m")
        self.assertEqual(format_minutes(120), "2h")
        self.assertEqual(format_minutes(1620), "1d 3h")
        self.assertIsNone(format_minutes(None))

    def test_percent_avoids_zero_division(self):
        self.assertEqual(percent(0, 0), 0)
        self.assertEqual(percent(1, 3), 33)

    def test_empty_statistics_and_chart(self):
        summary = get_ticket_summary(calculate_ticket_statistics([]))
        self.assertEqual(summary["total"], 0)
        self.assertEqual(summary["open"], {"count": 0, "percent": 0})
        chart = get_status_chart(summary)
        self.assertEqual([seg["length"] for seg in chart], [0, 0, 0])

    def test_donut_segments_cover_whole_circle(self):
        tickets = [{"status": "open"}, {"status": "open"}, {"status": "in_progress"}, {"status": "closed"}]
        chart = get_status_chart(get_ticket_summary(calculate_ticket_statistics(tickets)))
        self.assertAlmostEqual(sum(seg["length"] for seg in chart), 100, places=2)
        self.assertEqual(chart[0]["offset"], 25)       # first segment starts at 12 o'clock
        self.assertEqual(chart[1]["offset"], -25)      # starts after the first 50%

    def test_missing_timestamps_give_no_data(self):
        tickets = [{"status": "closed", "priority": "low", "created_at": "2026-12-01T10:00:00+00:00",
                    "first_response_at": None, "closed_at": None}]
        stats = calculate_ticket_statistics(tickets)
        self.assertIsNone(format_minutes(stats["avg_response_minutes"]))
        self.assertIsNone(format_minutes(stats["avg_resolution_minutes"]))

    def test_recent_tickets_sorted_by_time_then_id(self):
        same_time = "2026-12-01T10:00:00+00:00"
        tickets = [{"id": 1, "created_at": "2026-11-01T10:00:00+00:00"},
                   {"id": 2, "created_at": same_time}, {"id": 3, "created_at": same_time},
                   {"id": 4, "created_at": None}]
        self.assertEqual([t["id"] for t in get_recent_tickets(tickets, limit=3)], [3, 2, 1])

    def test_recent_activity_readable_and_ordered(self):
        logs = [
            {"id": 1, "ticket_id": 7, "user_id": 1, "action": "ticket_created", "old_value": None,
             "new_value": "open", "created_at": "2026-12-01T10:00:00+00:00"},
            {"id": 2, "ticket_id": 7, "user_id": 2, "action": "status_changed", "old_value": "open",
             "new_value": "in_progress", "created_at": "2026-12-01T11:00:00+00:00"},
            {"id": 3, "ticket_id": 7, "user_id": 2, "action": "priority_changed", "old_value": "low",
             "new_value": "high", "created_at": "2026-12-01T11:00:00+00:00"},
        ]
        tickets = [{"id": 7, "title": "Printer"}]
        activity = get_recent_activity(logs, tickets, {1: "alice", 2: "agent"}, limit=5)
        self.assertEqual([a["action"] for a in activity], ["priority_changed", "status_changed", "ticket_created"])
        self.assertEqual(activity[0]["label"], "Priority updated")
        self.assertEqual(activity[0]["change"], "High")
        self.assertEqual(activity[1]["change"], "In Progress")
        self.assertEqual(activity[2]["username"], "alice")
        self.assertEqual(activity[2]["ticket_title"], "Printer")


class TestDashboardData(TempDbTestCase):

    def setUp(self):
        super().setUp()
        self.alice = create_user("alice", PASSWORD, "requester")
        self.bob = create_user("bob", PASSWORD, "requester")
        self.agent = create_user("agent_one", PASSWORD, "agent")
        self.admin = create_user("boss", PASSWORD, "admin")

    def test_empty_dashboard(self):
        data = get_dashboard_data(self.admin, "admin")
        self.assertEqual(data["summary"]["total"], 0)
        self.assertIsNone(data["avg_response"])
        self.assertIsNone(data["avg_resolution"])
        self.assertEqual(data["recent_tickets"], [])
        self.assertEqual(data["recent_activity"], [])
        self.assertEqual([row["count"] for row in data["priority_rows"]], [0, 0, 0, 0])

    def test_status_counts_and_changes(self):
        t1 = create_ticket(self.alice, "One", "d", "other", "low")
        t2 = create_ticket(self.alice, "Two", "d", "other", "high")
        create_ticket(self.bob, "Three", "d", "other", "critical")
        update_ticket_status(t1, self.agent, "in_progress")
        update_ticket_status(t2, self.agent, "closed")

        s = get_dashboard_data(self.admin, "admin")["summary"]
        self.assertEqual((s["total"], s["open"]["count"], s["in_progress"]["count"], s["closed"]["count"]),
                         (3, 1, 1, 1))
        self.assertEqual(s["open"]["percent"], 33)

        update_ticket_status(t1, self.agent, "closed")   # dashboard reflects the change
        s = get_dashboard_data(self.admin, "admin")["summary"]
        self.assertEqual((s["in_progress"]["count"], s["closed"]["count"]), (0, 2))

        create_ticket(self.bob, "Four", "d", "other", "low")   # and new tickets
        self.assertEqual(get_dashboard_data(self.admin, "admin")["summary"]["total"], 4)

    def test_priority_distribution(self):
        for priority in ("low", "low", "high", "critical"):
            create_ticket(self.alice, "T", "d", "other", priority)
        rows = get_dashboard_data(self.admin, "admin")["priority_rows"]
        self.assertEqual([(r["priority"], r["count"], r["percent"]) for r in rows],
                         [("critical", 1, 25), ("high", 1, 25), ("medium", 0, 0), ("low", 2, 50)])

    def test_response_and_resolution_from_real_tickets(self):
        ticket = create_ticket(self.alice, "T", "d", "other", "low")
        self.assertIsNone(get_dashboard_data(self.admin, "admin")["avg_response"])
        add_comment(ticket, self.agent, "On it")
        update_ticket_status(ticket, self.agent, "closed")
        data = get_dashboard_data(self.admin, "admin")
        self.assertEqual(data["avg_response"], "0 min")   # measured, just very fast
        self.assertEqual(data["avg_resolution"], "0 min")

    def test_requester_data_isolation(self):
        create_ticket(self.alice, "Alice ticket", "d", "other", "low")
        bob_ticket = create_ticket(self.bob, "Bob ticket", "d", "network", "critical")
        add_comment(bob_ticket, self.agent, "Reply for Bob")

        data = get_dashboard_data(self.alice, "requester")
        self.assertEqual(data["summary"]["total"], 1)
        self.assertEqual([t["title"] for t in data["recent_tickets"]], ["Alice ticket"])
        self.assertTrue(all(a["ticket_id"] != bob_ticket for a in data["recent_activity"]))
        self.assertEqual(data["priority_rows"][0]["count"], 0)   # Bob's critical ticket not counted
        self.assertIsNone(data["avg_response"])                  # Bob's response not counted
        self.assertIsNone(data["assignments"])
        self.assertIsNone(data["operations"])

    def test_agent_assignment_count(self):
        t1 = create_ticket(self.alice, "A", "d", "other", "low")
        t2 = create_ticket(self.bob, "B", "d", "other", "low")
        create_ticket(self.bob, "C", "d", "other", "low")
        assign_ticket(t1, self.admin, self.agent)
        assign_ticket(t2, self.admin, self.agent)
        update_ticket_status(t2, self.agent, "closed")

        data = get_dashboard_data(self.agent, "agent")
        self.assertEqual(data["assignments"], {"total": 2, "active": 1})
        self.assertEqual(data["unassigned_open"], 1)
        self.assertEqual(data["summary"]["total"], 3)

    def test_recent_tickets_and_activity_newest_first(self):
        ids = [create_ticket(self.alice, f"Ticket {i}", "d", "other", "low") for i in range(7)]
        data = get_dashboard_data(self.admin, "admin")
        self.assertEqual([t["id"] for t in data["recent_tickets"]], ids[::-1][:5])
        self.assertEqual([a["ticket_id"] for a in data["recent_activity"]], ids[::-1][:5])


class TestDashboardWithDemoData(TempDbTestCase):

    def setUp(self):
        super().setUp()
        with contextlib.redirect_stdout(io.StringIO()):
            seed_data.seed()

    def test_admin_demo_counts_and_times(self):
        admin = get_user_by_username("demo_admin")
        data = get_dashboard_data(admin["id"], "admin")
        s = data["summary"]
        self.assertEqual((s["total"], s["open"]["count"], s["in_progress"]["count"], s["closed"]["count"]),
                         (10, 4, 3, 3))
        # Demo responses: 25, 40, 15, 35, 60, 10 min -> 30.83 min; resolutions: 240, 120, 360 min -> 4h
        self.assertEqual(data["avg_response"], "31 min")
        self.assertEqual(data["avg_resolution"], "4h")
        self.assertEqual(len(data["recent_activity"]), 5)
        self.assertIsNotNone(data["operations"])

    def test_demo_requester_sees_only_own(self):
        requester = get_user_by_username("demo_requester1")
        data = get_dashboard_data(requester["id"], "requester")
        self.assertEqual(data["summary"]["total"], 3)


class TestDashboardRoute(TempDbTestCase):

    def test_unauthenticated_redirects_to_login(self):
        response = self.client.get("/dashboard")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/login"))

    def test_render_with_no_records(self):
        create_user("boss", PASSWORD, "admin")
        self.login("boss")
        response = self.client.get("/dashboard")
        page = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("No tickets yet", page)
        self.assertIn("No data yet", page)
        self.assertIn("No activity recorded yet", page)

    def test_admin_dashboard_with_demo_data(self):
        with contextlib.redirect_stdout(io.StringIO()):
            seed_data.seed()
        self.login("demo_admin", "DemoAdmin123!")
        page = self.client.get("/dashboard").get_data(as_text=True)
        self.assertIn('<span class="kpi-value">10</span>', page)
        self.assertIn("Recorded operations", page)
        self.assertIn('href="/tickets?status=open"', page)
        self.assertIn("donut-segment", page)

    def test_agent_dashboard_shows_assignment_metric(self):
        create_user("agent_one", PASSWORD, "agent")
        self.login("agent_one")
        page = self.client.get("/dashboard").get_data(as_text=True)
        self.assertIn("Assigned to You", page)
        self.assertNotIn("Recorded operations", page)

    def test_requester_dashboard_hides_other_tickets(self):
        alice = create_user("alice", PASSWORD, "requester")
        bob = create_user("bob", PASSWORD, "requester")
        create_ticket(alice, "Alice visible ticket", "d", "other", "low")
        create_ticket(bob, "Bob private ticket", "d", "other", "low")
        self.login("alice")
        page = self.client.get("/dashboard").get_data(as_text=True)
        self.assertIn("Alice visible ticket", page)
        self.assertNotIn("Bob private ticket", page)
        self.assertNotIn("Assigned to You", page)
        self.assertNotIn("Unassigned (not closed)", page)


if __name__ == "__main__":
    unittest.main()
