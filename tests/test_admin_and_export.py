import csv
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import database
from app import app
from src.tickets import assign_ticket, create_ticket, get_ticket_by_id
from src.users import create_user, deactivate_user, get_user_by_id, get_user_by_username

PASSWORD = "Password123!"


class AdminTestCase(unittest.TestCase):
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

        self.admin = create_user("boss", PASSWORD, "admin")
        self.agent = create_user("agent_one", PASSWORD, "agent")
        self.alice = create_user("alice", PASSWORD, "requester")

    def login(self, username, password=PASSWORD):
        self.client = app.test_client()
        self.client.get("/login")
        with self.client.session_transaction() as sess:
            token = sess["csrf_token"]
        response = self.client.post("/login", data={
            "username": username, "password": password, "csrf_token": token})
        return response

    def csrf(self):
        with self.client.session_transaction() as sess:
            token = sess.get("csrf_token")
        if token is None:
            self.client.get("/dashboard")
            with self.client.session_transaction() as sess:
                token = sess["csrf_token"]
        return token

    def post(self, url, **data):
        data["csrf_token"] = self.csrf()
        return self.client.post(url, data=data)


class TestCsvExport(AdminTestCase):

    def setUp(self):
        super().setUp()
        self.t1 = create_ticket(self.alice, "Printer jam é ü", "Paper stuck", "hardware", "low")
        self.t2 = create_ticket(self.alice, "=HYPERLINK(\"http://evil\")", "-2+3", "software", "high")
        assign_ticket(self.t1, self.admin, self.agent)

    def read_csv(self, response):
        text = response.get_data(as_text=True)
        self.assertTrue(text.startswith("﻿"))          # UTF-8 BOM for Excel
        return list(csv.DictReader(io.StringIO(text.lstrip("﻿"))))

    def test_admin_and_agent_can_export(self):
        for username in ("boss", "agent_one"):
            self.login(username)
            response = self.client.get("/tickets/export")
            self.assertEqual(response.status_code, 200, username)
            self.assertEqual(len(self.read_csv(response)), 2)

    def test_requester_is_forbidden(self):
        self.login("alice")
        self.assertEqual(self.client.get("/tickets/export").status_code, 403)

    def test_unauthenticated_redirects_to_login(self):
        response = self.client.get("/tickets/export")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/login"))

    def test_download_headers_and_filename(self):
        self.login("boss")
        response = self.client.get("/tickets/export")
        self.assertEqual(response.mimetype, "text/csv")
        self.assertIn("charset=utf-8", response.headers["Content-Type"])
        disposition = response.headers["Content-Disposition"]
        self.assertRegex(disposition, r'^attachment; filename="helpdesk_tickets_\d{4}-\d{2}-\d{2}\.csv"$')

    def test_content_type_has_single_charset(self):
        # Regression: the header used to read "text/csv; charset=utf-8; charset=utf-8".
        self.login("boss")
        response = self.client.get("/tickets/export")
        self.assertEqual(response.headers["Content-Type"], "text/csv; charset=utf-8")
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertTrue(response.get_data().startswith("﻿".encode("utf-8")))

    def test_columns_utf8_and_usernames(self):
        self.login("boss")
        rows = self.read_csv(self.client.get("/tickets/export"))
        self.assertEqual(list(rows[0].keys()), [
            "id", "title", "description", "category", "priority", "status", "created_by",
            "assigned_to", "created_at", "updated_at", "first_response_at", "closed_at"])
        printer = next(r for r in rows if r["id"] == str(self.t1))
        self.assertEqual(printer["title"], "Printer jam é ü")
        self.assertEqual(printer["created_by"], "alice")
        self.assertEqual(printer["assigned_to"], "agent_one")

    def test_filters_are_applied(self):
        self.login("boss")
        rows = self.read_csv(self.client.get("/tickets/export?priority=low&q=Printer"))
        self.assertEqual([r["id"] for r in rows], [str(self.t1)])
        rows = self.read_csv(self.client.get(f"/tickets/export?assigned={self.agent}"))
        self.assertEqual([r["id"] for r in rows], [str(self.t1)])

    def test_empty_filtered_export(self):
        self.login("boss")
        response = self.client.get("/tickets/export?q=nothing-matches")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.read_csv(response), [])
        self.assertIn("id,title", response.get_data(as_text=True))   # header row still present

    def test_formula_injection_protected_but_database_unchanged(self):
        self.login("boss")
        rows = self.read_csv(self.client.get("/tickets/export"))
        evil = next(r for r in rows if r["id"] == str(self.t2))
        self.assertEqual(evil["title"], "'=HYPERLINK(\"http://evil\")")
        self.assertEqual(evil["description"], "'-2+3")
        self.assertEqual(get_ticket_by_id(self.t2)["title"], "=HYPERLINK(\"http://evil\")")

    def test_no_sensitive_fields(self):
        self.login("boss")
        text = self.client.get("/tickets/export").get_data(as_text=True)
        self.assertNotIn("password", text.lower())
        self.assertNotIn("scrypt", text)
        self.assertNotIn("pbkdf2", text)

    def test_export_button_only_for_staff(self):
        self.login("agent_one")
        self.assertIn("Export CSV", self.client.get("/tickets?status=open").get_data(as_text=True))
        self.assertIn("/tickets/export?status=open", self.client.get("/tickets?status=open").get_data(as_text=True))
        self.login("alice")
        self.assertNotIn("Export CSV", self.client.get("/tickets").get_data(as_text=True))


class TestUserManagementAccess(AdminTestCase):

    def test_admin_can_open_pages(self):
        self.login("boss")
        self.assertEqual(self.client.get("/users").status_code, 200)
        self.assertEqual(self.client.get("/users/new").status_code, 200)
        self.assertIn("User Management", self.client.get("/dashboard").get_data(as_text=True))

    def test_agent_and_requester_denied(self):
        for username in ("agent_one", "alice"):
            self.login(username)
            self.assertEqual(self.client.get("/users").status_code, 403, username)
            self.assertEqual(self.client.get("/users/new").status_code, 403, username)
            self.assertNotIn('href="/users"', self.client.get("/dashboard").get_data(as_text=True))

    def test_direct_unauthorized_posts_denied(self):
        self.login("agent_one")
        response = self.post("/users/new", username="hacker", password=PASSWORD,
                             confirm_password=PASSWORD, role="admin")
        self.assertEqual(response.status_code, 403)
        self.assertIsNone(get_user_by_username("hacker"))
        response = self.post(f"/users/{self.alice}/deactivate", confirm="yes")
        self.assertEqual(response.status_code, 403)
        self.assertTrue(get_user_by_id(self.alice)["is_active"])

    def test_unauthenticated_redirects_to_login(self):
        self.assertEqual(self.client.get("/users").status_code, 302)

    def test_csrf_required(self):
        self.login("boss")
        response = self.client.post("/users/new", data={
            "username": "nocsrf", "password": PASSWORD, "confirm_password": PASSWORD, "role": "agent"})
        self.assertEqual(response.status_code, 400)
        self.assertIsNone(get_user_by_username("nocsrf"))
        response = self.client.post(f"/users/{self.alice}/deactivate", data={"confirm": "yes"})
        self.assertEqual(response.status_code, 400)
        self.assertTrue(get_user_by_id(self.alice)["is_active"])


class TestCreateUser(AdminTestCase):

    def setUp(self):
        super().setUp()
        self.login("boss")

    def test_admin_creates_agent(self):
        response = self.post("/users/new", username="new_agent", password=PASSWORD,
                             confirm_password=PASSWORD, role="agent")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/users"))
        self.assertEqual(get_user_by_username("new_agent")["role"], "agent")

    def test_invalid_role_rejected(self):
        response = self.post("/users/new", username="weird", password=PASSWORD,
                             confirm_password=PASSWORD, role="superuser")
        self.assertEqual(response.status_code, 400)
        self.assertIn("Please choose a valid role.", response.get_data(as_text=True))
        self.assertIsNone(get_user_by_username("weird"))

    def test_duplicate_username_rejected(self):
        response = self.post("/users/new", username="alice", password=PASSWORD,
                             confirm_password=PASSWORD, role="agent")
        self.assertEqual(response.status_code, 400)
        self.assertIn("Username already exists.", response.get_data(as_text=True))

    def test_password_mismatch_and_passwords_not_repopulated(self):
        response = self.post("/users/new", username="mismatch", password="Secret12345!",
                             confirm_password="Other12345!", role="agent")
        page = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Passwords do not match.", page)
        self.assertIn('value="mismatch"', page)       # username kept
        self.assertNotIn("Secret12345!", page)         # password never sent back
        self.assertIsNone(get_user_by_username("mismatch"))

    def test_short_password_uses_backend_rule(self):
        response = self.post("/users/new", username="shorty", password="abc",
                             confirm_password="abc", role="requester")
        self.assertEqual(response.status_code, 400)
        self.assertIn("at least 8 characters", response.get_data(as_text=True))

    def test_public_registration_still_requester_only(self):
        self.client = app.test_client()
        self.client.get("/register")
        self.post("/register", username="public_user", password=PASSWORD,
                  confirm_password=PASSWORD, role="admin")
        self.assertEqual(get_user_by_username("public_user")["role"], "requester")


class TestDeactivation(AdminTestCase):

    def test_admin_deactivates_user_and_history_is_kept(self):
        ticket = create_ticket(self.alice, "Kept ticket", "d", "other", "low")
        self.login("boss")
        response = self.post(f"/users/{self.alice}/deactivate", confirm="yes")
        self.assertEqual(response.status_code, 302)
        self.assertFalse(get_user_by_id(self.alice)["is_active"])
        self.assertIsNotNone(get_user_by_id(self.alice))           # not deleted
        self.assertEqual(get_ticket_by_id(ticket)["created_by"], self.alice)

    def test_confirmation_required(self):
        self.login("boss")
        self.post(f"/users/{self.alice}/deactivate")
        self.assertTrue(get_user_by_id(self.alice)["is_active"])

    def test_cannot_deactivate_self(self):
        create_user("boss2", PASSWORD, "admin")
        self.login("boss")
        self.post(f"/users/{self.admin}/deactivate", confirm="yes")
        self.assertTrue(get_user_by_id(self.admin)["is_active"])
        self.assertIn("cannot deactivate your own account",
                      self.client.get("/users").get_data(as_text=True))

    def test_last_active_admin_is_protected(self):
        other_admin = create_user("boss2", PASSWORD, "admin")
        self.login("boss2")
        # Simulate the situation where boss2 is no longer counted (e.g. deactivated meanwhile).
        with patch("app.count_active_admins", return_value=1):
            self.post(f"/users/{self.admin}/deactivate", confirm="yes")
        self.assertTrue(get_user_by_id(self.admin)["is_active"])
        # With two active admins, one may deactivate the other.
        self.post(f"/users/{self.admin}/deactivate", confirm="yes")
        self.assertFalse(get_user_by_id(self.admin)["is_active"])
        self.assertTrue(get_user_by_id(other_admin)["is_active"])

    def test_nonexistent_and_already_inactive(self):
        self.login("boss")
        self.assertEqual(self.post("/users/9999/deactivate", confirm="yes").status_code, 404)
        deactivate_user(self.alice)
        response = self.post(f"/users/{self.alice}/deactivate", confirm="yes")
        self.assertEqual(response.status_code, 302)
        self.assertIn("already inactive", self.client.get("/users").get_data(as_text=True))

    def test_deactivated_user_cannot_login_and_session_ends(self):
        self.login("agent_one")          # login() gives each user a fresh test client
        agent_client = self.client
        self.assertEqual(agent_client.get("/dashboard").status_code, 200)

        self.login("boss")
        self.post(f"/users/{self.agent}/deactivate", confirm="yes")

        self.assertEqual(agent_client.get("/dashboard").status_code, 302)   # session ended
        response = self.login("agent_one")
        self.assertEqual(response.status_code, 401)                         # login refused


class TestUserList(AdminTestCase):

    def setUp(self):
        super().setUp()
        deactivate_user(self.alice)
        self.login("boss")

    def test_no_password_hash_exposed(self):
        page = self.client.get("/users").get_data(as_text=True)
        self.assertNotIn("scrypt", page)
        self.assertNotIn("pbkdf2", page)
        self.assertNotIn("password_hash", page)

    def test_search_and_filters(self):
        page = self.client.get("/users?q=agent").get_data(as_text=True)
        self.assertIn("agent_one", page)
        self.assertNotIn("alice", page)
        page = self.client.get("/users?status=inactive").get_data(as_text=True)
        self.assertIn("alice", page)
        self.assertNotIn("agent_one", page)
        page = self.client.get("/users?role=admin").get_data(as_text=True)
        self.assertIn("1 user match your filters", page)
        page = self.client.get("/users?role=bogus&status=bogus")
        self.assertEqual(page.status_code, 200)
        self.assertIn("3 users", page.get_data(as_text=True))

    def test_no_deactivate_button_for_self_or_inactive(self):
        page = self.client.get("/users").get_data(as_text=True)
        self.assertNotIn(f"/users/{self.admin}/deactivate", page)
        self.assertNotIn(f"/users/{self.alice}/deactivate", page)
        self.assertIn(f"/users/{self.agent}/deactivate", page)


if __name__ == "__main__":
    unittest.main()
