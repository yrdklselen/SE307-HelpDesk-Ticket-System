"""Regression tests for the Phase 9 fixes: whitespace-only passwords, whole-word
priority keywords, Turkish case-insensitive search, explicit agent selection
and missing usernames. Database tests use a temporary SQLite file.
"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import database
from app import app
from src.activity_log import get_logs_by_ticket
from src.priority import calculate_priority
from src.tickets import create_ticket, get_ticket_by_id
from src.users import authenticate_user, create_user, get_user_by_username

PASSWORD = "Password123!"


class TempDbTestCase(unittest.TestCase):

    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        db_patch = patch.object(database, "DB_PATH", Path(temp_dir.name) / "qa.db")
        db_patch.start()
        self.addCleanup(db_patch.stop)
        database.init_db()

    def count(self, table):
        connection = database.get_connection()
        try:
            return connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        finally:
            connection.close()


# ---------------------------------------------------------------- fix 1

class TestWhitespaceOnlyPasswords(TempDbTestCase):

    def test_whitespace_only_passwords_rejected(self):
        for number, password in enumerate((" " * 8, "\t" * 8, " \t \n \t \r\n ", " " * 20)):
            with self.subTest(password=repr(password)), self.assertRaises(ValueError):
                create_user(f"spaces{number}", password, "requester")
        self.assertEqual(self.count("users"), 0)

    def test_internal_spaces_are_kept(self):
        password = "correct horse battery"
        user_id = create_user("phrase", password, "requester")
        self.assertEqual(authenticate_user("phrase", password)["id"], user_id)
        # The password is not stripped: other spacing does not authenticate.
        self.assertIsNone(authenticate_user("phrase", "correcthorsebattery"))

    def test_leading_and_trailing_spaces_are_kept(self):
        user_id = create_user("padded", "  secret12  ", "requester")
        self.assertEqual(authenticate_user("padded", "  secret12  ")["id"], user_id)
        self.assertIsNone(authenticate_user("padded", "secret12"))

    def test_existing_rules_unchanged(self):
        self.assertIsNotNone(create_user("normal", PASSWORD, "agent"))
        with self.assertRaises(ValueError):
            create_user("short", "abc def", "requester")   # 7 characters
        self.assertIsNotNone(create_user("eight", "abcd efg", "requester"))

    def test_registration_page_shows_the_error(self):
        app.config["TESTING"] = True
        client = app.test_client()
        client.get("/register")
        with client.session_transaction() as sess:
            token = sess["csrf_token"]
        response = client.post("/register", data={
            "username": "blank", "password": " " * 8, "confirm_password": " " * 8, "csrf_token": token})
        self.assertEqual(response.status_code, 400)
        self.assertIsNone(get_user_by_username("blank"))


# ---------------------------------------------------------------- fix 2

class TestWholeWordPriorityKeywords(unittest.TestCase):

    def test_false_positives_are_gone(self):
        for title in ("Cannot download the report", "Dropdown menu misaligned",
                      "Markdown preview is blank", "Scheduled shutdown notice",
                      "Hatay office printer", "Website was unblocked", "Terrorism training video",
                      "Countdown widget", "Insecurity questionnaire"):
            with self.subTest(title=title):
                self.assertEqual(calculate_priority({"title": title, "description": ""}), "Low")

    def test_genuine_matches_with_punctuation(self):
        cases = {
            "Server is down.": "Critical",
            "Server down!": "Critical",
            "(outage) in building B": "Critical",
            "ACİL destek gerekiyor.": "High",
            "GÜVENLİK açığı!": "Critical",
            "VERİ KAYBI yaşandı.": "Critical",
            "Application failed.": "High",
            "Yazıcı çalışmıyor": "High",
            "Hata: disk dolu": "High",
            "error,": "High",
            "data loss after update": "Critical",
            "\"urgent\"": "High",
            "down-time reported": "Critical",
        }
        for title, expected in cases.items():
            with self.subTest(title=title):
                self.assertEqual(calculate_priority({"title": title, "description": ""}), expected)

    def test_multi_word_keywords_need_both_words(self):
        self.assertEqual(calculate_priority({"title": "Data lossless compression"}), "Low")
        self.assertEqual(calculate_priority({"title": "Veri kaybı"}), "Critical")

    def test_precedence_and_other_rules_unchanged(self):
        self.assertEqual(calculate_priority({"title": "Urgent: outage"}), "Critical")
        self.assertEqual(calculate_priority({"title": "x", "category": "billing"}), "High")
        self.assertEqual(calculate_priority(
            {"title": "Mouse", "created_at": "2026-12-08T12:00:00+00:00"},
            now=__import__("datetime").datetime(2026, 12, 10, 12, 0, tzinfo=__import__("datetime").timezone.utc)),
            "High")


# ---------------------------------------------------------------- fix 3 and fix 4 (Flask)

class FlaskTestCase(TempDbTestCase):

    def setUp(self):
        super().setUp()
        app.config["TESTING"] = True
        self.client = app.test_client()
        self.alice = create_user("alice", PASSWORD, "requester")
        self.bob = create_user("bob", PASSWORD, "requester")
        self.agent = create_user("agent_one", PASSWORD, "agent")
        self.agent2 = create_user("agent_two", PASSWORD, "agent")

    def login(self, username):
        self.client.get("/login")
        with self.client.session_transaction() as sess:
            token = sess["csrf_token"]
        response = self.client.post("/login", data={
            "username": username, "password": PASSWORD, "csrf_token": token})
        self.assertEqual(response.status_code, 302)

    def post(self, url, **data):
        self.client.get("/dashboard")
        with self.client.session_transaction() as sess:
            data["csrf_token"] = sess["csrf_token"]
        return self.client.post(url, data=data)

    def listed_titles(self, query):
        page = self.client.get(f"/tickets?{query}").get_data(as_text=True)
        return {title for title in self.titles if f">{title}<" in page}


class TestTurkishSearch(FlaskTestCase):

    def setUp(self):
        super().setUp()
        self.titles = ["Şifre sıfırlama", "YAZICI kağıt sıkıştı", "GÜVENLİK uyarısı",
                       "Printer offline", "İnternet yavaş", "Bob ŞİFRE talebi"]
        owners = [self.alice, self.alice, self.alice, self.alice, self.alice, self.bob]
        for title, owner in zip(self.titles, owners):
            create_ticket(owner, title, "Açıklama", "other", "low")

    def test_turkish_queries_ignore_case(self):
        self.login("agent_one")
        cases = {
            "q=şifre": {"Şifre sıfırlama", "Bob ŞİFRE talebi"},
            "q=ŞİFRE": {"Şifre sıfırlama", "Bob ŞİFRE talebi"},
            "q=yazıcı": {"YAZICI kağıt sıkıştı"},
            "q=güvenlik": {"GÜVENLİK uyarısı"},
            "q=internet": {"İnternet yavaş"},
            "q=printer": {"Printer offline"},
            "q=PRINTER": {"Printer offline"},
            "q=açıklama": set(self.titles),          # description match
        }
        for query, expected in cases.items():
            with self.subTest(query=query):
                self.assertEqual(self.listed_titles(query), expected)

    def test_requester_still_sees_only_own_tickets(self):
        self.login("alice")
        self.assertEqual(self.listed_titles("q=şifre"), {"Şifre sıfırlama"})

    def test_search_is_combined_with_filters_and_export(self):
        self.login("agent_one")
        self.assertEqual(self.listed_titles("q=şifre&status=closed"), set())
        rows = self.client.get("/tickets/export?q=%C5%9Fifre").get_data().decode("utf-8-sig")
        self.assertIn("Şifre sıfırlama", rows)
        self.assertIn("Bob ŞİFRE talebi", rows)
        self.assertNotIn("Printer offline", rows)

    def test_percent_and_underscore_are_plain_characters(self):
        self.login("agent_one")
        self.assertEqual(self.listed_titles("q=%25"), set())
        self.assertEqual(self.listed_titles("q=_"), set())


class TestExplicitAgentSelection(FlaskTestCase):

    def setUp(self):
        super().setUp()
        self.titles = []
        self.ticket = create_ticket(self.alice, "Laptop", "Broken", "hardware", "low")

    def test_unassigned_ticket_shows_placeholder(self):
        self.login("agent_one")
        page = self.client.get(f"/tickets/{self.ticket}").get_data(as_text=True)
        self.assertIn('<select id="agent" name="agent_id" class="select" required>', page)
        self.assertIn('<option value="" disabled selected>Choose an agent</option>', page)
        self.assertNotIn(f'<option value="{self.agent}" selected', page)

    def test_assigned_ticket_keeps_current_agent_selected(self):
        self.login("agent_one")
        self.post(f"/tickets/{self.ticket}/assign", agent_id=str(self.agent2))
        page = self.client.get(f"/tickets/{self.ticket}").get_data(as_text=True)
        self.assertIn('<option value="" disabled>Choose an agent</option>', page)
        self.assertIn(f'<option value="{self.agent2}" selected>agent_two</option>', page)

    def test_empty_selection_changes_nothing(self):
        self.login("agent_one")
        for value in ("", "  ", "abc", "0"):
            with self.subTest(value=value):
                response = self.post(f"/tickets/{self.ticket}/assign", agent_id=value)
                self.assertEqual(response.status_code, 302)
        self.assertIsNone(get_ticket_by_id(self.ticket)["assigned_to"])
        self.assertEqual([l["action"] for l in get_logs_by_ticket(self.ticket)], ["ticket_created"])
        page = self.client.get(f"/tickets/{self.ticket}").get_data(as_text=True)
        self.assertIn("Please choose an agent.", page)


# ---------------------------------------------------------------- fix 5

class TestMissingUsernames(TempDbTestCase):

    def test_create_user_rejects_missing_username(self):
        for username in (None, 123, ["alice"]):
            with self.subTest(username=username), self.assertRaises(ValueError):
                create_user(username, PASSWORD, "requester")
        self.assertEqual(self.count("users"), 0)

    def test_lookup_and_authentication_return_none(self):
        create_user("alice", PASSWORD, "requester")
        for username in (None, 123):
            with self.subTest(username=username):
                self.assertIsNone(get_user_by_username(username))
                self.assertIsNone(authenticate_user(username, PASSWORD))
        self.assertIsNone(authenticate_user("alice", None))

    def test_valid_usernames_unchanged(self):
        user_id = create_user("  alice  ", PASSWORD, "requester")
        self.assertEqual(get_user_by_username(" alice ")["id"], user_id)
        self.assertEqual(authenticate_user("alice ", PASSWORD)["id"], user_id)


if __name__ == "__main__":
    unittest.main()
