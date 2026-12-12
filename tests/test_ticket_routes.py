import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import database
from app import app
from src.comments import get_comments_by_ticket
from src.tickets import create_ticket, get_ticket_by_id, update_ticket_status
from src.activity_log import get_logs_by_ticket
from src.users import create_user, deactivate_user

PASSWORD = "Password123!"


class TicketRoutesTestCase(unittest.TestCase):
    """Each test runs against its own temporary SQLite database."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        db_patch = patch.object(database, "DB_PATH", Path(self.temp_dir.name) / "test.db")
        db_patch.start()
        self.addCleanup(db_patch.stop)
        database.init_db()

        app.config["TESTING"] = True
        self.client = app.test_client()

        self.alice = create_user("alice", PASSWORD, "requester")
        self.bob = create_user("bob", PASSWORD, "requester")
        self.agent = create_user("agent_one", PASSWORD, "agent")
        self.agent2 = create_user("agent_two", PASSWORD, "agent")
        self.admin = create_user("boss", PASSWORD, "admin")

        self.alice_ticket = create_ticket(self.alice, "Alice printer jam", "Paper stuck", "hardware", "low")
        self.bob_ticket = create_ticket(self.bob, "Bob VPN secret", "VPN keeps dropping", "network", "medium")

    # ----- helpers

    def login(self, username):
        self.client.get("/login")
        with self.client.session_transaction() as sess:
            token = sess["csrf_token"]
        response = self.client.post("/login", data={
            "username": username, "password": PASSWORD, "csrf_token": token})
        self.assertEqual(response.status_code, 302)

    def csrf(self):
        with self.client.session_transaction() as sess:
            token = sess.get("csrf_token")
        if token is None:
            self.client.get("/dashboard")  # rendering a page creates the token
            with self.client.session_transaction() as sess:
                token = sess["csrf_token"]
        return token

    def post(self, url, **data):
        data["csrf_token"] = self.csrf()
        return self.client.post(url, data=data)


class TestAccessControl(TicketRoutesTestCase):

    def test_unauthenticated_access_redirects_to_login(self):
        for url in ("/tickets", "/tickets/new", f"/tickets/{self.alice_ticket}"):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302, url)
            self.assertTrue(response.headers["Location"].endswith("/login"))

    def test_unauthenticated_post_redirects_to_login(self):
        self.client.get("/login")  # get a valid CSRF token without signing in
        response = self.post(f"/tickets/{self.alice_ticket}/comments", content="Hello")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(get_comments_by_ticket(self.alice_ticket)), 0)

    def test_requester_sees_only_own_tickets(self):
        self.login("alice")
        page = self.client.get("/tickets").get_data(as_text=True)
        self.assertIn("Alice printer jam", page)
        self.assertNotIn("Bob VPN secret", page)

    def test_requester_cannot_open_another_ticket(self):
        self.login("alice")
        response = self.client.get(f"/tickets/{self.bob_ticket}")
        self.assertEqual(response.status_code, 403)
        self.assertNotIn("VPN keeps dropping", response.get_data(as_text=True))

    def test_filters_cannot_bypass_ownership(self):
        self.login("alice")
        for query in ("?q=VPN", "?category=network", "?status=open&priority=medium",
                      f"?assigned={self.agent}", "?assigned=unassigned", "?created_by=%d" % self.bob):
            page = self.client.get("/tickets" + query).get_data(as_text=True)
            self.assertNotIn("Bob VPN secret", page, query)

    def test_agent_and_admin_see_all_tickets(self):
        for username in ("agent_one", "boss"):
            self.client = app.test_client()
            self.login(username)
            page = self.client.get("/tickets").get_data(as_text=True)
            self.assertIn("Alice printer jam", page)
            self.assertIn("Bob VPN secret", page)

    def test_nonexistent_ticket_returns_404(self):
        self.login("boss")
        self.assertEqual(self.client.get("/tickets/9999").status_code, 404)
        self.assertEqual(self.client.get("/tickets/99999999999999999999999").status_code, 404)
        self.assertEqual(self.post("/tickets/9999/comments", content="Hi").status_code, 404)
        self.assertEqual(self.post("/tickets/9999/status", status="closed").status_code, 404)


class TestTicketList(TicketRoutesTestCase):

    def test_search_and_filters(self):
        self.login("agent_one")
        page = self.client.get("/tickets?q=printer").get_data(as_text=True)
        self.assertIn("Alice printer jam", page)
        self.assertNotIn("Bob VPN secret", page)
        self.assertIn("1 ticket match your filters", page)

        page = self.client.get("/tickets?priority=medium&category=network").get_data(as_text=True)
        self.assertIn("Bob VPN secret", page)
        self.assertNotIn("Alice printer jam", page)

    def test_assigned_agent_filter(self):
        self.login("agent_one")
        self.post(f"/tickets/{self.alice_ticket}/assign", agent_id=self.agent)
        page = self.client.get(f"/tickets?assigned={self.agent}").get_data(as_text=True)
        self.assertIn("Alice printer jam", page)
        self.assertNotIn("Bob VPN secret", page)
        page = self.client.get("/tickets?assigned=unassigned").get_data(as_text=True)
        self.assertIn("Bob VPN secret", page)
        self.assertNotIn("Alice printer jam", page)

    def test_invalid_filter_values_are_ignored(self):
        self.login("agent_one")
        response = self.client.get("/tickets?status=deleted&priority=x&category=y&assigned=abc")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Bob VPN secret", response.get_data(as_text=True))

    def test_no_matching_results_empty_state(self):
        self.login("alice")
        page = self.client.get("/tickets?q=nothing-matches-this").get_data(as_text=True)
        self.assertIn("No matching tickets", page)

    def test_no_tickets_empty_state(self):
        create_user("newbie", PASSWORD, "requester")
        self.login("newbie")
        self.assertIn("No tickets yet", self.client.get("/tickets").get_data(as_text=True))

    def test_usernames_shown_instead_of_ids(self):
        self.login("boss")
        self.post(f"/tickets/{self.alice_ticket}/assign", agent_id=self.agent)
        page = self.client.get("/tickets").get_data(as_text=True)
        self.assertIn("agent_one", page)
        self.assertIn("Unassigned", page)


class TestCreateTicket(TicketRoutesTestCase):

    def test_create_ticket_page_loads(self):
        self.login("alice")
        page = self.client.get("/tickets/new").get_data(as_text=True)
        self.assertIn("Priority is automatically determined based on your request.", page)
        self.assertNotIn('name="priority"', page)

    def test_create_ticket_uses_session_user_and_redirects(self):
        self.login("alice")
        response = self.post("/tickets/new", title="Monitor flickers", description="Screen flickers",
                             category="hardware", created_by=self.bob)
        self.assertEqual(response.status_code, 302)
        ticket_id = int(response.headers["Location"].rsplit("/", 1)[1])
        ticket = get_ticket_by_id(ticket_id)
        self.assertEqual(ticket["created_by"], self.alice)
        self.assertEqual(ticket["status"], "open")

    def test_automatic_priority_ignores_submitted_priority(self):
        self.login("alice")
        response = self.post("/tickets/new", title="Production server down",
                             description="Main service outage", category="network", priority="low")
        ticket_id = int(response.headers["Location"].rsplit("/", 1)[1])
        self.assertEqual(get_ticket_by_id(ticket_id)["priority"], "critical")

    def test_invalid_category_rejected(self):
        self.login("alice")
        response = self.post("/tickets/new", title="Title", description="Desc", category="billing")
        self.assertEqual(response.status_code, 400)
        self.assertIn("Please choose a category.", response.get_data(as_text=True))
        self.assertEqual(len(self.client.get("/tickets").get_data(as_text=True).split("cell-title")) - 1, 1)

    def test_empty_title_and_description_rejected_and_values_kept(self):
        self.login("alice")
        response = self.post("/tickets/new", title="   ", description="", category="software")
        page = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Please enter a title.", page)
        self.assertIn("Please describe the problem.", page)
        self.assertIn('value="software" selected', page)

    def test_create_ticket_requires_csrf(self):
        self.login("alice")
        response = self.client.post("/tickets/new", data={
            "title": "No token", "description": "x", "category": "other"})
        self.assertEqual(response.status_code, 400)


class TestTicketDetailAndComments(TicketRoutesTestCase):

    def test_ticket_details_page(self):
        self.login("alice")
        page = self.client.get(f"/tickets/{self.alice_ticket}").get_data(as_text=True)
        self.assertIn("Alice printer jam", page)
        self.assertIn("Paper stuck", page)
        self.assertIn("created the ticket", page)
        self.assertIn("No response yet", page)

    def test_requester_can_comment_on_own_ticket(self):
        self.login("alice")
        response = self.post(f"/tickets/{self.alice_ticket}/comments", content="Still broken")
        self.assertEqual(response.status_code, 302)
        comments = get_comments_by_ticket(self.alice_ticket)
        self.assertEqual([c["content"] for c in comments], ["Still broken"])
        self.assertIn("Still broken", self.client.get(f"/tickets/{self.alice_ticket}").get_data(as_text=True))

    def test_requester_cannot_comment_on_other_ticket(self):
        self.login("alice")
        response = self.post(f"/tickets/{self.bob_ticket}/comments", content="Sneaky")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(len(get_comments_by_ticket(self.bob_ticket)), 0)

    def test_empty_comment_rejected(self):
        self.login("alice")
        self.post(f"/tickets/{self.alice_ticket}/comments", content="   ")
        self.assertEqual(len(get_comments_by_ticket(self.alice_ticket)), 0)

    def test_closed_ticket_rejects_comments(self):
        update_ticket_status(self.alice_ticket, self.admin, "closed")
        self.login("agent_one")
        response = self.post(f"/tickets/{self.alice_ticket}/comments", content="Too late")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(get_comments_by_ticket(self.alice_ticket)), 0)
        page = self.client.get(f"/tickets/{self.alice_ticket}").get_data(as_text=True)
        self.assertIn("does not accept new comments", page)

    def test_staff_comment_sets_first_response(self):
        self.login("agent_one")
        self.post(f"/tickets/{self.alice_ticket}/comments", content="Looking into it")
        ticket = get_ticket_by_id(self.alice_ticket)
        self.assertIsNotNone(ticket["first_response_at"])
        page = self.client.get(f"/tickets/{self.alice_ticket}").get_data(as_text=True)
        self.assertIn("message-staff", page)
        self.assertNotIn("No response yet", page)

    def test_comment_content_is_escaped(self):
        self.login("alice")
        self.post(f"/tickets/{self.alice_ticket}/comments", content="<script>alert(1)</script>")
        page = self.client.get(f"/tickets/{self.alice_ticket}").get_data(as_text=True)
        self.assertNotIn("<script>alert(1)</script>", page)
        self.assertIn("&lt;script&gt;", page)

    def test_comment_requires_csrf(self):
        self.login("alice")
        response = self.client.post(f"/tickets/{self.alice_ticket}/comments", data={"content": "x"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(len(get_comments_by_ticket(self.alice_ticket)), 0)


class TestAssignment(TicketRoutesTestCase):

    def test_admin_assigns_active_agent(self):
        self.login("boss")
        self.post(f"/tickets/{self.alice_ticket}/assign", agent_id=self.agent)
        self.assertEqual(get_ticket_by_id(self.alice_ticket)["assigned_to"], self.agent)

    def test_inactive_agent_cannot_be_assigned(self):
        deactivate_user(self.agent2)
        self.login("boss")
        self.post(f"/tickets/{self.alice_ticket}/assign", agent_id=self.agent2)
        self.assertIsNone(get_ticket_by_id(self.alice_ticket)["assigned_to"])
        page = self.client.get(f"/tickets/{self.alice_ticket}").get_data(as_text=True)
        self.assertNotIn(f'<option value="{self.agent2}"', page)

    def test_cannot_assign_requester_or_missing_user(self):
        self.login("agent_one")
        for target in (self.bob, 9999, "abc"):
            self.post(f"/tickets/{self.alice_ticket}/assign", agent_id=target)
        self.assertIsNone(get_ticket_by_id(self.alice_ticket)["assigned_to"])

    def test_requester_cannot_assign(self):
        self.login("alice")
        response = self.post(f"/tickets/{self.alice_ticket}/assign", agent_id=self.agent)
        self.assertEqual(response.status_code, 403)
        self.assertIsNone(get_ticket_by_id(self.alice_ticket)["assigned_to"])

    def test_assign_requires_csrf(self):
        self.login("boss")
        response = self.client.post(f"/tickets/{self.alice_ticket}/assign", data={"agent_id": self.agent})
        self.assertEqual(response.status_code, 400)
        self.assertIsNone(get_ticket_by_id(self.alice_ticket)["assigned_to"])


class TestStatusAndPriority(TicketRoutesTestCase):

    def test_valid_status_transitions_and_close(self):
        self.login("agent_one")
        self.post(f"/tickets/{self.alice_ticket}/status", status="in_progress")
        self.assertEqual(get_ticket_by_id(self.alice_ticket)["status"], "in_progress")
        self.post(f"/tickets/{self.alice_ticket}/status", status="closed")
        ticket = get_ticket_by_id(self.alice_ticket)
        self.assertEqual(ticket["status"], "closed")
        self.assertIsNotNone(ticket["closed_at"])

    def test_invalid_status_transition_rejected(self):
        update_ticket_status(self.alice_ticket, self.admin, "closed")
        self.login("agent_one")
        for bad in ("in_progress", "deleted"):
            self.post(f"/tickets/{self.alice_ticket}/status", status=bad)
            self.assertEqual(get_ticket_by_id(self.alice_ticket)["status"], "closed")

    def test_reopen_closed_ticket(self):
        update_ticket_status(self.alice_ticket, self.admin, "closed")
        self.login("agent_one")
        self.post(f"/tickets/{self.alice_ticket}/status", status="open")
        ticket = get_ticket_by_id(self.alice_ticket)
        self.assertEqual(ticket["status"], "open")
        self.assertIsNone(ticket["closed_at"])

    def test_only_valid_next_statuses_offered(self):
        update_ticket_status(self.alice_ticket, self.admin, "closed")
        self.login("agent_one")
        page = self.client.get(f"/tickets/{self.alice_ticket}").get_data(as_text=True)
        self.assertIn('<option value="open">Reopen</option>', page)
        self.assertNotIn('<option value="in_progress">', page)

    def test_status_select_has_placeholder_and_no_preselected_status(self):
        update_ticket_status(self.alice_ticket, self.admin, "in_progress")
        self.login("agent_one")
        page = self.client.get(f"/tickets/{self.alice_ticket}").get_data(as_text=True)
        self.assertIn('<select id="new-status" name="status" class="select" required>', page)
        self.assertIn('<option value="" disabled selected>Choose a status</option>', page)
        self.assertIn('<option value="open">Open</option>', page)
        self.assertIn('<option value="closed">Closed</option>', page)

    def test_empty_status_is_rejected_without_change(self):
        update_ticket_status(self.alice_ticket, self.admin, "in_progress")
        self.login("agent_one")
        response = self.post(f"/tickets/{self.alice_ticket}/status", status="")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(get_ticket_by_id(self.alice_ticket)["status"], "in_progress")
        page = self.client.get(f"/tickets/{self.alice_ticket}").get_data(as_text=True)
        self.assertIn("Please choose a status.", page)

    def test_add_comment_button_has_accessible_name(self):
        self.login("alice")
        page = self.client.get(f"/tickets/{self.alice_ticket}").get_data(as_text=True)
        self.assertIn('class="btn btn-primary btn-sm" aria-label="Add comment"', page)

    def test_requester_status_rules_follow_backend(self):
        self.login("alice")
        self.post(f"/tickets/{self.alice_ticket}/status", status="closed")  # own ticket: allowed by backend
        self.assertEqual(get_ticket_by_id(self.alice_ticket)["status"], "closed")
        response = self.post(f"/tickets/{self.bob_ticket}/status", status="closed")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(get_ticket_by_id(self.bob_ticket)["status"], "open")

    def test_status_requires_csrf(self):
        self.login("agent_one")
        response = self.client.post(f"/tickets/{self.alice_ticket}/status", data={"status": "closed"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(get_ticket_by_id(self.alice_ticket)["status"], "open")

    def test_agent_updates_priority(self):
        self.login("agent_one")
        self.post(f"/tickets/{self.alice_ticket}/priority", priority="critical")
        self.assertEqual(get_ticket_by_id(self.alice_ticket)["priority"], "critical")

    def test_invalid_priority_rejected(self):
        self.login("agent_one")
        self.post(f"/tickets/{self.alice_ticket}/priority", priority="urgent")
        self.assertEqual(get_ticket_by_id(self.alice_ticket)["priority"], "low")

    def test_requester_cannot_update_priority(self):
        self.login("alice")
        response = self.post(f"/tickets/{self.alice_ticket}/priority", priority="critical")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(get_ticket_by_id(self.alice_ticket)["priority"], "low")

    def test_priority_requires_csrf(self):
        self.login("agent_one")
        response = self.client.post(f"/tickets/{self.alice_ticket}/priority", data={"priority": "high"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(get_ticket_by_id(self.alice_ticket)["priority"], "low")

    def test_activity_history_is_recorded_and_shown(self):
        self.login("agent_one")
        self.post(f"/tickets/{self.alice_ticket}/assign", agent_id=self.agent)
        self.post(f"/tickets/{self.alice_ticket}/status", status="in_progress")
        self.post(f"/tickets/{self.alice_ticket}/priority", priority="high")
        self.post(f"/tickets/{self.alice_ticket}/comments", content="Working on it")
        actions = [log["action"] for log in get_logs_by_ticket(self.alice_ticket)]
        self.assertEqual(actions, ["ticket_created", "ticket_assigned", "status_changed",
                                   "priority_changed", "comment_added"])
        page = self.client.get(f"/tickets/{self.alice_ticket}").get_data(as_text=True)
        self.assertIn("assigned the ticket to agent_one", page)
        self.assertIn("changed the status from Open to In Progress", page)
        self.assertIn("changed the priority from Low to High", page)


if __name__ == "__main__":
    unittest.main()
