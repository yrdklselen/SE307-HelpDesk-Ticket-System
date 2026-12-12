"""End-to-end workflows through the Flask test client, and dashboard figures
checked against independent read-only SQL queries.

Each test uses its own temporary SQLite database.
"""
import csv
import io
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import database
from app import app
from src.activity_log import get_logs_by_ticket
from src.comments import add_comment, get_comments_by_ticket
from src.dashboard import get_dashboard_data
from src.statistics import calculate_ticket_statistics
from src.tickets import (
    assign_ticket, create_ticket, get_ticket_by_id, update_ticket_priority, update_ticket_status,
)
from src.users import create_user, get_user_by_username

PASSWORD = "Password123!"
TICKET_LINK = re.compile(r'href="/tickets/(\d+)"')


class Browser:
    """One signed-in user with their own cookies and CSRF token."""

    def __init__(self, testcase):
        self.t = testcase
        self.client = app.test_client()

    def token(self):
        with self.client.session_transaction() as sess:
            token = sess.get("csrf_token")
        for url in ("/dashboard", "/login"):  # rendering any page creates the token
            if token is not None:
                break
            self.client.get(url)
            with self.client.session_transaction() as sess:
                token = sess.get("csrf_token")
        return token

    def login(self, username, password=PASSWORD, expect=302):
        self.client.get("/login")
        response = self.client.post("/login", data={
            "username": username, "password": password, "csrf_token": self.token()})
        self.t.assertEqual(response.status_code, expect)
        return self

    def get(self, url):
        return self.client.get(url)

    def page(self, url, status=200):
        response = self.client.get(url)
        self.t.assertEqual(response.status_code, status, url)
        return response.get_data(as_text=True)

    def post(self, url, **data):
        data["csrf_token"] = self.token()
        return self.client.post(url, data=data)


class WorkflowTestCase(unittest.TestCase):

    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        db_patch = patch.object(database, "DB_PATH", Path(temp_dir.name) / "qa.db")
        db_patch.start()
        self.addCleanup(db_patch.stop)
        database.init_db()
        app.config["TESTING"] = True

    def sql(self, query, params=()):
        connection = database.get_connection()
        try:
            return connection.execute(query, params).fetchall()
        finally:
            connection.close()

    def browser(self, username=None):
        browser = Browser(self)
        return browser.login(username) if username else browser

    def ticket_ids_on_page(self, html):
        return {int(i) for i in TICKET_LINK.findall(html)}

    def csv_rows(self, response):
        self.assertEqual(response.status_code, 200)
        return list(csv.DictReader(io.StringIO(response.get_data().decode("utf-8-sig"))))


# ---------------------------------------------------------------- scenario 1

class TestScenarioRequesterToResolution(WorkflowTestCase):

    def test_full_ticket_lifecycle(self):
        agent_id = create_user("agent_ali", PASSWORD, "agent")

        visitor = Browser(self)
        response = visitor.post("/register", username="new_requester", password=PASSWORD,
                                confirm_password=PASSWORD)
        self.assertEqual(response.status_code, 302)
        requester_id = get_user_by_username("new_requester")["id"]
        self.assertEqual(get_user_by_username("new_requester")["role"], "requester")

        requester = visitor.login("new_requester")
        response = requester.post("/tickets/new", title="VPN error on laptop",
                                  description="Connection failed twice", category="network")
        self.assertEqual(response.status_code, 302)
        ticket_id = int(response.headers["Location"].rsplit("/", 1)[1])
        self.assertEqual(get_ticket_by_id(ticket_id)["priority"], "high")  # "error"/"failed" keywords

        agent = self.browser("agent_ali")
        self.assertIn("VPN error on laptop", agent.page(f"/tickets/{ticket_id}"))
        agent.post(f"/tickets/{ticket_id}/assign", agent_id=str(agent_id))
        agent.post(f"/tickets/{ticket_id}/status", status="in_progress")
        agent.post(f"/tickets/{ticket_id}/comments", content="Please reinstall the VPN client.")

        self.assertIn("Please reinstall the VPN client.", requester.page(f"/tickets/{ticket_id}"))

        agent.post(f"/tickets/{ticket_id}/status", status="closed")

        ticket = get_ticket_by_id(ticket_id)
        self.assertEqual((ticket["status"], ticket["assigned_to"]), ("closed", agent_id))
        self.assertTrue(ticket["created_at"] <= ticket["first_response_at"] <= ticket["closed_at"])
        self.assertEqual(ticket["updated_at"], ticket["closed_at"])

        history = [(l["user_id"], l["action"], l["old_value"], l["new_value"])
                   for l in get_logs_by_ticket(ticket_id)]
        self.assertEqual(history, [
            (requester_id, "ticket_created", None, "open"),
            (agent_id, "ticket_assigned", None, str(agent_id)),
            (agent_id, "status_changed", "open", "in_progress"),
            (agent_id, "comment_added", None, "Please reinstall the VPN client."),
            (agent_id, "status_changed", "in_progress", "closed"),
        ])

        data = get_dashboard_data(requester_id, "requester")
        self.assertEqual(data["summary"]["total"], 1)
        self.assertEqual(data["summary"]["closed"]["count"], 1)
        self.assertIsNotNone(data["avg_response"])
        self.assertIsNotNone(data["avg_resolution"])
        self.assertIn("Closed", requester.page(f"/tickets/{ticket_id}"))


# ---------------------------------------------------------------- scenario 2

class TestScenarioAgentDeactivation(WorkflowTestCase):

    def test_deactivated_agent_loses_session_but_history_remains(self):
        create_user("boss", PASSWORD, "admin")
        requester_id = create_user("req", PASSWORD, "requester")
        ticket_id = create_ticket(requester_id, "Monitor flickers", "Since Monday", "hardware", "low")

        admin = self.browser("boss")
        response = admin.post("/users/new", username="temp_agent", role="agent",
                              password=PASSWORD, confirm_password=PASSWORD)
        self.assertEqual(response.status_code, 302)
        agent_id = get_user_by_username("temp_agent")["id"]
        admin.post(f"/tickets/{ticket_id}/assign", agent_id=str(agent_id))

        agent = self.browser("temp_agent")
        agent.post(f"/tickets/{ticket_id}/comments", content="Replacing the cable.")

        response = admin.post(f"/users/{agent_id}/deactivate", confirm="yes")
        self.assertEqual(response.status_code, 302)
        self.assertFalse(get_user_by_username("temp_agent")["is_active"])

        # The open session is ended on the very next request.
        response = agent.get("/dashboard")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/login"))
        self.assertEqual(agent.post(f"/tickets/{ticket_id}/comments", content="Still here?").status_code, 302)
        self.browser().login("temp_agent", expect=401)

        # History is preserved.
        ticket = get_ticket_by_id(ticket_id)
        self.assertEqual(ticket["assigned_to"], agent_id)
        self.assertIsNotNone(ticket["first_response_at"])
        self.assertEqual([c["content"] for c in get_comments_by_ticket(ticket_id)], ["Replacing the cable."])
        self.assertIn("temp_agent", admin.page(f"/tickets/{ticket_id}"))

        # The inactive agent is no longer offered for new assignments.
        page = admin.page(f"/tickets/{ticket_id}")
        self.assertNotIn(f'<option value="{agent_id}"', page)


# ---------------------------------------------------------------- scenario 3

class TestScenarioReopen(WorkflowTestCase):

    def test_close_reopen_respond_close(self):
        requester_id = create_user("req", PASSWORD, "requester")
        create_user("agent", PASSWORD, "agent")
        ticket_id = create_ticket(requester_id, "Outlook crashes", "On start", "software", "medium")
        agent = self.browser("agent")
        requester = self.browser("req")

        agent.post(f"/tickets/{ticket_id}/comments", content="Try safe mode.")
        first_response = get_ticket_by_id(ticket_id)["first_response_at"]
        agent.post(f"/tickets/{ticket_id}/status", status="closed")
        first_close = get_ticket_by_id(ticket_id)["closed_at"]
        self.assertIsNotNone(first_close)

        requester.post(f"/tickets/{ticket_id}/comments", content="Comment while closed")
        self.assertEqual(len(get_comments_by_ticket(ticket_id)), 1)

        requester.post(f"/tickets/{ticket_id}/status", status="open")
        reopened = get_ticket_by_id(ticket_id)
        self.assertEqual(reopened["status"], "open")
        self.assertIsNone(reopened["closed_at"])

        requester.post(f"/tickets/{ticket_id}/comments", content="It crashed again.")
        agent.post(f"/tickets/{ticket_id}/comments", content="Reinstalling Outlook.")
        agent.post(f"/tickets/{ticket_id}/status", status="closed")

        final = get_ticket_by_id(ticket_id)
        self.assertEqual(final["first_response_at"], first_response)
        self.assertGreaterEqual(final["closed_at"], first_close)
        self.assertEqual(final["updated_at"], final["closed_at"])
        self.assertEqual(len(get_comments_by_ticket(ticket_id)), 3)
        changes = [(l["old_value"], l["new_value"]) for l in get_logs_by_ticket(ticket_id)
                   if l["action"] == "status_changed"]
        self.assertEqual(changes, [("open", "closed"), ("closed", "open"), ("open", "closed")])
        stamps = [l["created_at"] for l in get_logs_by_ticket(ticket_id)]
        self.assertEqual(stamps, sorted(stamps))

        stats = calculate_ticket_statistics([final])
        self.assertIsNotNone(stats["avg_resolution_minutes"])


# ---------------------------------------------------------------- scenario 4

class TestScenarioFiltersAndExport(WorkflowTestCase):

    def setUp(self):
        super().setUp()
        self.req = create_user("req", PASSWORD, "requester")
        self.agent = create_user("agent", PASSWORD, "agent")
        self.agent2 = create_user("agent2", PASSWORD, "agent")
        specs = [
            ("VPN, office \"A\"", "network", "high", self.agent, "open"),
            ("VPN home", "network", "high", self.agent, "in_progress"),
            ("VPN slow", "network", "low", self.agent, "open"),
            ("VPN printer", "hardware", "high", self.agent, "open"),
            ("Mail VPN", "network", "high", self.agent2, "open"),
            ("Disk full", "hardware", "medium", None, "open"),
            ("VPN token", "network", "high", None, "open"),
        ]
        self.ids = {}
        for title, category, priority, assignee, status in specs:
            ticket_id = create_ticket(self.req, title, "Multi\nline, \"quoted\" Türkçe", category, priority)
            if assignee:
                assign_ticket(ticket_id, self.agent, assignee)
            if status != "open":
                update_ticket_status(ticket_id, self.agent, status)
            self.ids[title] = ticket_id
        self.staff = self.browser("agent")

    def check(self, query, expected_titles):
        expected = {self.ids[t] for t in expected_titles}
        listed = self.ticket_ids_on_page(self.staff.page(f"/tickets?{query}"))
        exported = self.csv_rows(self.staff.get(f"/tickets/export?{query}"))
        self.assertEqual(listed, expected, query)
        self.assertEqual({int(r["id"]) for r in exported}, expected, query)
        return exported

    def test_combined_filters_match_export(self):
        rows = self.check(f"q=vpn&status=open&priority=high&category=network&assigned={self.agent}",
                          ['VPN, office "A"'])
        row = rows[0]
        ticket = get_ticket_by_id(self.ids['VPN, office "A"'])
        self.assertEqual(row["title"], ticket["title"])
        self.assertEqual(row["description"], ticket["description"])
        self.assertEqual(row["created_by"], "req")
        self.assertEqual(row["assigned_to"], "agent")
        self.assertEqual(row["closed_at"], "")

        self.check("q=vpn&assigned=unassigned", ["VPN token"])
        self.check("category=hardware", ["VPN printer", "Disk full"])
        self.check("status=in_progress", ["VPN home"])
        self.check("q=VPN&priority=high", ['VPN, office "A"', "VPN home", "VPN printer",
                                           "Mail VPN", "VPN token"])

    def test_filtered_list_matches_independent_sql(self):
        sql_ids = {r["id"] for r in self.sql(
            "SELECT id FROM tickets WHERE status = 'open' AND category = 'network' "
            "AND (title LIKE '%vpn%' OR description LIKE '%vpn%')")}
        self.assertEqual(self.ticket_ids_on_page(
            self.staff.page("/tickets?q=vpn&status=open&category=network")), sql_ids)

    def test_export_does_not_modify_database(self):
        before = self.sql("SELECT * FROM tickets ORDER BY id")
        logs_before = self.sql("SELECT COUNT(*) FROM activity_logs")[0][0]
        self.staff.get("/tickets/export?q=vpn")
        self.assertEqual([tuple(r) for r in self.sql("SELECT * FROM tickets ORDER BY id")],
                         [tuple(r) for r in before])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM activity_logs")[0][0], logs_before)


# ---------------------------------------------------------------- scenario 5

class TestScenarioEmptyDatabase(WorkflowTestCase):

    def test_empty_states(self):
        create_user("boss", PASSWORD, "admin")
        admin = self.browser("boss")

        page = admin.page("/dashboard")
        self.assertIn("No tickets yet. The chart will appear once tickets are created.", page)
        self.assertIn("No activity recorded yet.", page)
        self.assertEqual(page.count('class="kpi-value">0<'), 4)

        self.assertIn("No tickets yet", admin.page("/tickets"))
        self.assertIn("No matching tickets", admin.page("/tickets?q=printer"))

        rows = admin.get("/tickets/export").get_data().decode("utf-8-sig").splitlines()
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0].startswith("id,title,description"))

        data = get_dashboard_data(get_user_by_username("boss")["id"], "admin")
        self.assertEqual(data["summary"]["total"], 0)
        self.assertEqual(data["unassigned_open"], 0)
        self.assertTrue(all(op["count"] == 0 for op in data["operations"]))


# ---------------------------------------------------------------- dashboard vs SQL

class TestDashboardMatchesSql(WorkflowTestCase):
    """After every change the dashboard must agree with direct SQL queries."""

    def setUp(self):
        super().setUp()
        self.admin = create_user("boss", PASSWORD, "admin")
        self.agent = create_user("agent", PASSWORD, "agent")
        self.agent2 = create_user("agent2", PASSWORD, "agent")
        self.req = create_user("req", PASSWORD, "requester")
        self.req2 = create_user("req2", PASSWORD, "requester")

    def expected_from_sql(self, created_by=None):
        where, params = ("WHERE created_by = ?", (created_by,)) if created_by else ("", ())
        total = self.sql(f"SELECT COUNT(*) FROM tickets {where}", params)[0][0]
        by_status = dict(self.sql(f"SELECT status, COUNT(*) FROM tickets {where} GROUP BY status", params))
        by_priority = dict(self.sql(f"SELECT priority, COUNT(*) FROM tickets {where} GROUP BY priority", params))
        unassigned = self.sql(
            "SELECT COUNT(*) FROM tickets WHERE assigned_to IS NULL AND status != 'closed'")[0][0]
        operations = dict(self.sql("SELECT action, COUNT(*) FROM activity_logs GROUP BY action"))
        recent = [r["id"] for r in self.sql(
            f"SELECT id FROM tickets {where} ORDER BY created_at DESC, id DESC LIMIT 5", params)]
        avg_response = self.sql(
            "SELECT AVG((julianday(first_response_at) - julianday(created_at)) * 1440) FROM tickets "
            + (where + " AND" if where else "WHERE") + " first_response_at IS NOT NULL", params)[0][0]
        return total, by_status, by_priority, unassigned, operations, recent, avg_response

    def assert_matches(self):
        for user_id, role, own in ((self.admin, "admin", None), (self.agent, "agent", None),
                                   (self.req, "requester", self.req)):
            with self.subTest(role=role):
                data = get_dashboard_data(user_id, role)
                total, by_status, by_priority, unassigned, operations, recent, avg_response = \
                    self.expected_from_sql(own)
                summary = data["summary"]
                self.assertEqual(summary["total"], total)
                for status in ("open", "in_progress", "closed"):
                    count = by_status.get(status, 0)
                    self.assertEqual(summary[status]["count"], count)
                    self.assertEqual(summary[status]["percent"],
                                     round(count * 100 / total) if total else 0)
                self.assertEqual({row["priority"]: row["count"] for row in data["priority_rows"]},
                                 {p: by_priority.get(p, 0) for p in ("low", "medium", "high", "critical")})
                if total:
                    self.assertAlmostEqual(sum(seg["length"] for seg in data["status_chart"]), 100, places=2)
                self.assertEqual([t["id"] for t in data["recent_tickets"]], recent)
                stats = calculate_ticket_statistics(
                    self.sql("SELECT * FROM tickets " + ("WHERE created_by = ?" if own else ""),
                             (own,) if own else ()))
                if avg_response is None:
                    self.assertIsNone(stats["avg_response_minutes"])
                else:
                    self.assertAlmostEqual(stats["avg_response_minutes"], avg_response, delta=0.01)
                if role in ("admin", "agent"):
                    self.assertEqual(data["unassigned_open"], unassigned)
                if role == "agent":
                    assigned = self.sql("SELECT COUNT(*), SUM(status != 'closed') FROM tickets "
                                        "WHERE assigned_to = ?", (self.agent,))[0]
                    self.assertEqual(data["assignments"], {"total": assigned[0], "active": assigned[1] or 0})
                if role == "admin":
                    labels = {"Ticket created": "ticket_created", "Ticket assigned": "ticket_assigned",
                              "Status changed": "status_changed", "Priority updated": "priority_changed",
                              "Comment added": "comment_added"}
                    self.assertEqual({labels[op["label"]]: op["count"] for op in data["operations"]},
                                     {a: operations.get(a, 0) for a in labels.values()})

    def test_dashboard_follows_every_change(self):
        self.assert_matches()                                                     # empty
        t1 = create_ticket(self.req, "Network outage", "Floor 2", "network")      # auto critical
        t2 = create_ticket(self.req, "Keyboard", "Sticky keys", "hardware", "low")
        t3 = create_ticket(self.req2, "Login error", "Locked out", "account")      # auto high
        self.assert_matches()
        assign_ticket(t1, self.admin, self.agent)
        self.assert_matches()
        assign_ticket(t1, self.admin, self.agent2)                                # reassign
        assign_ticket(t2, self.agent, self.agent)
        self.assert_matches()
        update_ticket_priority(t2, self.agent, "medium")
        self.assert_matches()
        update_ticket_status(t2, self.agent, "in_progress")
        self.assert_matches()
        add_comment(t3, self.agent, "Password reset sent")                       # staff response
        add_comment(t1, self.agent2, "Switch replaced")
        self.assert_matches()
        update_ticket_status(t1, self.agent2, "closed")
        update_ticket_status(t3, self.agent, "closed")
        self.assert_matches()
        update_ticket_status(t1, self.req, "open")                                # reopen
        self.assert_matches()

        # The rendered page shows the same totals.
        page = self.browser("boss").page("/dashboard")
        self.assertIn('class="kpi-value">3<', page)

    def test_recent_activity_newest_first(self):
        t1 = create_ticket(self.req, "A", "a", "other", "low")
        assign_ticket(t1, self.admin, self.agent)
        add_comment(t1, self.agent, "Hi")
        update_ticket_status(t1, self.agent, "closed")
        data = get_dashboard_data(self.admin, "admin")
        expected = [(r["action"], r["ticket_id"]) for r in self.sql(
            "SELECT action, ticket_id FROM activity_logs ORDER BY created_at DESC, id DESC LIMIT 5")]
        self.assertEqual([(a["action"], a["ticket_id"]) for a in data["recent_activity"]], expected)

        requester_view = get_dashboard_data(self.req2, "requester")
        self.assertEqual(requester_view["summary"]["total"], 0)
        self.assertEqual(requester_view["recent_activity"], [])


if __name__ == "__main__":
    unittest.main()
