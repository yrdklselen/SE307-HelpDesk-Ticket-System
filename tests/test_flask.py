import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from werkzeug.exceptions import Forbidden

import database
from app import app, role_required
from src.users import create_user, deactivate_user, get_user_by_username


class FlaskTestCase(unittest.TestCase):
    """Every test gets its own temporary SQLite database."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        db_patch = patch.object(database, "DB_PATH", Path(self.temp_dir.name) / "test.db")
        db_patch.start()
        self.addCleanup(db_patch.stop)
        database.init_db()

        app.config["TESTING"] = True
        self.client = app.test_client()

    # ----- helpers

    def get_csrf_token(self, page="/login"):
        self.client.get(page)  # visiting a form page creates the token
        with self.client.session_transaction() as sess:
            return sess["csrf_token"]

    def login(self, username, password):
        token = self.get_csrf_token("/login")
        return self.client.post("/login", data={
            "username": username, "password": password, "csrf_token": token,
        })

    def register(self, username, password, confirm=None, **extra):
        token = self.get_csrf_token("/register")
        data = {"username": username, "password": password,
                "confirm_password": password if confirm is None else confirm,
                "csrf_token": token}
        data.update(extra)
        return self.client.post("/register", data=data)

    def session_user_id(self):
        with self.client.session_transaction() as sess:
            return sess.get("user_id")


class TestPublicPages(FlaskTestCase):

    def test_login_page_loads(self):
        response = self.client.get("/login")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Sign in", response.data)
        self.assertIn(b'name="csrf_token"', response.data)

    def test_register_page_loads(self):
        response = self.client.get("/register")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Create your account", response.data)

    def test_index_page_loads(self):
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_unknown_page_returns_404(self):
        self.assertEqual(self.client.get("/does-not-exist").status_code, 404)


class TestRegistration(FlaskTestCase):

    def test_successful_registration(self):
        response = self.register("new_user", "Password123!")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/login"))
        user = get_user_by_username("new_user")
        self.assertIsNotNone(user)
        self.assertEqual(user["role"], "requester")

    def test_duplicate_username_rejected(self):
        create_user("taken", "Password123!", "requester")
        response = self.register("taken", "Password123!")
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Username already exists.", response.data)

    def test_password_confirmation_mismatch(self):
        response = self.register("mismatch", "Password123!", confirm="Different123!")
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Passwords do not match.", response.data)
        self.assertIsNone(get_user_by_username("mismatch"))

    def test_short_password_uses_backend_validation(self):
        response = self.register("shorty", "abc")
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"at least 8 characters", response.data)
        self.assertIsNone(get_user_by_username("shorty"))

    def test_public_registration_cannot_create_privileged_user(self):
        self.register("sneaky", "Password123!", role="admin")
        self.assertEqual(get_user_by_username("sneaky")["role"], "requester")


class TestLoginLogout(FlaskTestCase):

    def setUp(self):
        super().setUp()
        self.user_id = create_user("alice", "Password123!", "agent")

    def test_successful_login(self):
        response = self.login("alice", "Password123!")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/dashboard"))
        self.assertEqual(self.session_user_id(), self.user_id)

    def test_login_clears_previous_session(self):
        with self.client.session_transaction() as sess:
            sess["leftover"] = "old data"
        self.login("alice", "Password123!")
        with self.client.session_transaction() as sess:
            self.assertNotIn("leftover", sess)

    def test_incorrect_credentials(self):
        response = self.login("alice", "WrongPassword!")
        self.assertEqual(response.status_code, 401)
        self.assertIn(b"Invalid username or password.", response.data)
        self.assertIsNone(self.session_user_id())

    def test_inactive_user_rejected(self):
        deactivate_user(self.user_id)
        response = self.login("alice", "Password123!")
        self.assertEqual(response.status_code, 401)
        self.assertIn(b"deactivated", response.data)
        self.assertIsNone(self.session_user_id())

    def test_logout_clears_session(self):
        self.login("alice", "Password123!")
        token = self.get_csrf_token("/dashboard")
        response = self.client.post("/logout", data={"csrf_token": token})
        self.assertEqual(response.status_code, 302)
        self.assertIsNone(self.session_user_id())
        self.assertEqual(self.client.get("/dashboard").status_code, 302)

    def test_logout_requires_post(self):
        self.assertEqual(self.client.get("/logout").status_code, 405)


class TestDashboardAccess(FlaskTestCase):

    def test_unauthenticated_dashboard_redirects_to_login(self):
        response = self.client.get("/dashboard")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/login"))

    def test_authenticated_dashboard(self):
        create_user("bob", "Password123!", "admin")
        self.login("bob", "Password123!")
        response = self.client.get("/dashboard")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Welcome, bob", response.data)
        self.assertIn(b"badge-role-admin", response.data)

    def test_deactivated_user_session_is_ended(self):
        user_id = create_user("carol", "Password123!", "requester")
        self.login("carol", "Password123!")
        deactivate_user(user_id)
        response = self.client.get("/dashboard")
        self.assertEqual(response.status_code, 302)
        self.assertIsNone(self.session_user_id())


class TestCsrfProtection(FlaskTestCase):

    def test_login_without_csrf_token_rejected(self):
        create_user("dave", "Password123!", "requester")
        self.client.get("/login")
        response = self.client.post("/login", data={"username": "dave", "password": "Password123!"})
        self.assertEqual(response.status_code, 400)
        self.assertIsNone(self.session_user_id())

    def test_logout_with_wrong_csrf_token_rejected(self):
        user_id = create_user("erin", "Password123!", "requester")
        self.login("erin", "Password123!")
        response = self.client.post("/logout", data={"csrf_token": "wrong"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.session_user_id(), user_id)

    def test_register_without_csrf_token_rejected(self):
        response = self.client.post("/register", data={
            "username": "frank", "password": "Password123!", "confirm_password": "Password123!"})
        self.assertEqual(response.status_code, 400)
        self.assertIsNone(get_user_by_username("frank"))


class TestRoleRequired(FlaskTestCase):

    def call_admin_only_view(self, role):
        @role_required("admin")
        def admin_only_view():
            return "secret"

        with app.test_request_context("/"):
            from flask import g
            g.user = {"id": 1, "username": "x", "role": role, "is_active": 1}
            return admin_only_view()

    def test_admin_is_allowed(self):
        self.assertEqual(self.call_admin_only_view("admin"), "secret")

    def test_other_roles_are_forbidden(self):
        for role in ("agent", "requester"):
            with self.assertRaises(Forbidden):
                self.call_admin_only_view(role)


class TestMissingDatabase(unittest.TestCase):

    def test_missing_database_is_not_created(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            missing = Path(temp_dir) / "missing.db"
            with patch.object(database, "DB_PATH", missing):
                response = app.test_client().get("/login")
            self.assertEqual(response.status_code, 503)
            self.assertFalse(missing.exists())


if __name__ == "__main__":
    unittest.main()
