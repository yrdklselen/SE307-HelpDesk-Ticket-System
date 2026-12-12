"""QA edge-case tests for users, tickets, comments and activity logging.

Every test runs against its own temporary SQLite database. The tests only
cover behaviour that is not already checked in test_users.py,
test_integration.py or test_backend_regression.py.
"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import database
import src.comments as comments_module
import src.tickets as tickets_module
from src.activity_log import (
    _insert_log, get_logs_by_ticket, get_logs_for_user, get_visible_logs,
)
from src.comments import add_comment, get_comments_by_ticket, get_comments_for_user
from src.tickets import (
    ALLOWED_TRANSITIONS, VALID_CATEGORIES, VALID_STATUSES, assign_ticket, create_ticket,
    get_ticket_by_id, update_ticket_priority, update_ticket_status,
)
from src.users import (
    authenticate_user, create_user, deactivate_user, get_user_by_id, get_user_by_username,
)

PASSWORD = "Password123!"


class BackendTestCase(unittest.TestCase):

    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        db_patch = patch.object(database, "DB_PATH", Path(temp_dir.name) / "qa.db")
        db_patch.start()
        self.addCleanup(db_patch.stop)
        database.init_db()

        self.requester = create_user("requester", PASSWORD, "requester")
        self.other = create_user("other", PASSWORD, "requester")
        self.agent = create_user("agent_a", PASSWORD, "agent")
        self.agent2 = create_user("agent_b", PASSWORD, "agent")
        self.admin = create_user("admin", PASSWORD, "admin")
        self.ticket = create_ticket(self.requester, "Printer jam", "Paper stuck", "hardware", "low")

    def count(self, table):
        connection = database.get_connection()
        try:
            return connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        finally:
            connection.close()

    def raw_user(self, user_id):
        connection = database.get_connection()
        try:
            return connection.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        finally:
            connection.close()

    def actions(self, ticket_id):
        return [log["action"] for log in get_logs_by_ticket(ticket_id)]


# ---------------------------------------------------------------- users

class TestUserEdgeCases(BackendTestCase):

    def test_whitespace_only_username_rejected(self):
        before = self.count("users")
        for name in ("   ", "\t\n"):
            with self.assertRaises(ValueError):
                create_user(name, PASSWORD, "requester")
        self.assertEqual(self.count("users"), before)

    def test_surrounding_spaces_are_removed_before_duplicate_check(self):
        user_id = create_user("  spaced  ", PASSWORD, "requester")
        self.assertEqual(get_user_by_id(user_id)["username"], "spaced")
        with self.assertRaises(ValueError):
            create_user("spaced ", PASSWORD, "requester")

    def test_unicode_username_round_trip(self):
        user_id = create_user("şükrü_İnce", PASSWORD, "agent")
        self.assertEqual(get_user_by_username("şükrü_İnce")["id"], user_id)
        self.assertEqual(authenticate_user("şükrü_İnce", PASSWORD)["id"], user_id)

    def test_password_length_boundary(self):
        with self.assertRaises(ValueError):
            create_user("seven", "a" * 7, "requester")
        user_id = create_user("eight", "a" * 8, "requester")
        self.assertIsNotNone(authenticate_user("eight", "a" * 8))
        self.assertIsNotNone(user_id)

    def test_role_is_case_sensitive(self):
        for role in ("Admin", "AGENT", "", None, "superuser"):
            with self.subTest(role=role), self.assertRaises(ValueError):
                create_user(f"user_{role}", PASSWORD, role)

    def test_failed_duplicate_registration_changes_nothing(self):
        original_hash = self.raw_user(self.requester)["password_hash"]
        before = self.count("users")
        with self.assertRaises(ValueError):
            create_user("requester", "AnotherPass1!", "admin")
        self.assertEqual(self.count("users"), before)
        stored = self.raw_user(self.requester)
        self.assertEqual(stored["password_hash"], original_hash)
        self.assertEqual(stored["role"], "requester")
        self.assertIsNone(authenticate_user("requester", "AnotherPass1!"))

    def test_lookups_never_return_password_hash(self):
        self.assertNotIn("password_hash", get_user_by_id(self.requester).keys())
        self.assertNotIn("password_hash", get_user_by_username("requester").keys())
        self.assertNotIn("password_hash", authenticate_user("requester", PASSWORD))

    def test_deactivation_keeps_hash_and_history(self):
        original_hash = self.raw_user(self.agent)["password_hash"]
        assign_ticket(self.ticket, self.admin, self.agent)
        add_comment(self.ticket, self.agent, "Looking into it")
        self.assertTrue(deactivate_user(self.agent))
        self.assertFalse(deactivate_user(self.agent))  # repeated deactivation
        self.assertEqual(self.raw_user(self.agent)["password_hash"], original_hash)
        self.assertIsNone(authenticate_user("agent_a", PASSWORD))
        self.assertEqual(get_ticket_by_id(self.ticket)["assigned_to"], self.agent)
        self.assertEqual(len(get_comments_by_ticket(self.ticket)), 1)

    def test_missing_users(self):
        self.assertIsNone(get_user_by_id(9999))
        self.assertIsNone(get_user_by_username("nobody"))
        self.assertFalse(deactivate_user(9999))


# ---------------------------------------------------------------- tickets

class TestTicketCreation(BackendTestCase):

    def test_blank_title_or_description_creates_nothing(self):
        tickets, logs = self.count("tickets"), self.count("activity_logs")
        for title, description in (("", "x"), ("   ", "x"), ("x", ""), ("x", " \n "), (None, "x")):
            with self.subTest(title=title, description=description), self.assertRaises(ValueError):
                create_ticket(self.requester, title, description, "other")
        self.assertEqual((self.count("tickets"), self.count("activity_logs")), (tickets, logs))

    def test_title_and_description_are_trimmed(self):
        ticket_id = create_ticket(self.requester, "  VPN  ", "  Drops  ", "network", "low")
        ticket = get_ticket_by_id(ticket_id)
        self.assertEqual((ticket["title"], ticket["description"]), ("VPN", "Drops"))

    def test_all_valid_categories(self):
        for category in VALID_CATEGORIES:
            with self.subTest(category=category):
                ticket_id = create_ticket(self.requester, "t", "d", category, "low")
                self.assertEqual(get_ticket_by_id(ticket_id)["category"], category)

    def test_invalid_categories(self):
        for category in ("Hardware", "billing", "", None):
            with self.subTest(category=category), self.assertRaises(ValueError):
                create_ticket(self.requester, "t", "d", category)

    def test_explicit_priorities(self):
        for given, stored in (("low", "low"), ("HIGH", "high"), (" Critical ", "critical")):
            with self.subTest(given=given):
                ticket_id = create_ticket(self.requester, "Outage", "d", "other", given)
                self.assertEqual(get_ticket_by_id(ticket_id)["priority"], stored)
        for bad in ("urgent", "0", "lowest"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                create_ticket(self.requester, "t", "d", "other", bad)

    def test_blank_priority_uses_automatic_rules(self):
        ticket_id = create_ticket(self.requester, "Server outage", "d", "network", "  ")
        self.assertEqual(get_ticket_by_id(ticket_id)["priority"], "critical")

    def test_inactive_or_missing_creator_rejected(self):
        deactivate_user(self.other)
        before = self.count("tickets")
        for creator in (self.other, 9999):
            with self.subTest(creator=creator), self.assertRaises(ValueError):
                create_ticket(creator, "t", "d", "other", "low")
        self.assertEqual(self.count("tickets"), before)

    def test_new_ticket_initial_state(self):
        ticket = get_ticket_by_id(self.ticket)
        self.assertEqual(ticket["status"], "open")
        self.assertIsNone(ticket["assigned_to"])
        self.assertIsNone(ticket["first_response_at"])
        self.assertIsNone(ticket["closed_at"])
        self.assertEqual(ticket["created_at"], ticket["updated_at"])
        log = get_logs_by_ticket(self.ticket)[0]
        self.assertEqual((log["action"], log["user_id"], log["old_value"], log["new_value"]),
                         ("ticket_created", self.requester, None, "open"))
        self.assertEqual(log["created_at"], ticket["created_at"])


class TestMissingTickets(BackendTestCase):

    def test_operations_on_missing_ticket(self):
        self.assertIsNone(get_ticket_by_id(9999))
        self.assertFalse(update_ticket_status(9999, self.agent, "closed"))
        self.assertFalse(update_ticket_priority(9999, self.agent, "high"))
        self.assertFalse(assign_ticket(9999, self.agent, self.agent))
        with self.assertRaises(ValueError):
            add_comment(9999, self.agent, "Hello")
        self.assertEqual(self.count("activity_logs"), 1)  # only the setUp ticket's log


class TestAssignment(BackendTestCase):

    def test_assignment_targets(self):
        deactivate_user(self.agent2)
        for target in (self.requester, self.admin, self.agent2, 9999):
            with self.subTest(target=target), self.assertRaises(ValueError):
                assign_ticket(self.ticket, self.admin, target)
        self.assertIsNone(get_ticket_by_id(self.ticket)["assigned_to"])
        self.assertEqual(self.actions(self.ticket), ["ticket_created"])

    def test_requester_and_inactive_staff_cannot_assign(self):
        with self.assertRaises(PermissionError):
            assign_ticket(self.ticket, self.requester, self.agent)
        deactivate_user(self.admin)
        with self.assertRaises(ValueError):
            assign_ticket(self.ticket, self.admin, self.agent)

    def test_reassignment_and_repeat(self):
        with patch.object(tickets_module, "_now", side_effect=[
                "2026-12-01T10:00:00+00:00", "2026-12-01T11:00:00+00:00", "2026-12-01T12:00:00+00:00"]):
            assign_ticket(self.ticket, self.admin, self.agent)
            assign_ticket(self.ticket, self.agent, self.agent2)
            assign_ticket(self.ticket, self.admin, self.agent2)   # same agent again
        ticket = get_ticket_by_id(self.ticket)
        self.assertEqual(ticket["assigned_to"], self.agent2)
        self.assertEqual(ticket["updated_at"], "2026-12-01T11:00:00+00:00")  # repeat changed nothing
        logs = [log for log in get_logs_by_ticket(self.ticket) if log["action"] == "ticket_assigned"]
        self.assertEqual([(l["user_id"], l["old_value"], l["new_value"]) for l in logs], [
            (self.admin, None, str(self.agent)),
            (self.agent, str(self.agent), str(self.agent2)),
        ])


class TestStatusWorkflow(BackendTestCase):

    def move_to(self, status):
        """Put the setUp ticket into the given status through valid transitions."""
        if status == "in_progress":
            update_ticket_status(self.ticket, self.admin, "in_progress")
        elif status == "closed":
            update_ticket_status(self.ticket, self.admin, "closed")

    def test_full_transition_matrix(self):
        for start in VALID_STATUSES:
            for target in VALID_STATUSES:
                if start == target:
                    continue
                with self.subTest(start=start, target=target):
                    self.ticket = create_ticket(self.requester, "t", "d", "other", "low")
                    self.move_to(start)
                    if target in ALLOWED_TRANSITIONS[start]:
                        self.assertTrue(update_ticket_status(self.ticket, self.agent, target))
                        self.assertEqual(get_ticket_by_id(self.ticket)["status"], target)
                    else:
                        before = self.count("activity_logs")
                        with self.assertRaises(ValueError):
                            update_ticket_status(self.ticket, self.agent, target)
                        self.assertEqual(get_ticket_by_id(self.ticket)["status"], start)
                        self.assertEqual(self.count("activity_logs"), before)

    def test_unknown_status_rejected(self):
        for bad in ("deleted", "Closed", "", None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                update_ticket_status(self.ticket, self.agent, bad)

    def test_close_reopen_close_timestamps(self):
        times = ["2026-12-01T10:00:00+00:00", "2026-12-01T11:00:00+00:00",
                 "2026-12-01T12:00:00+00:00", "2026-12-01T13:00:00+00:00"]
        with patch.object(tickets_module, "_now", side_effect=times):
            update_ticket_status(self.ticket, self.agent, "closed")
            closed_once = get_ticket_by_id(self.ticket)
            update_ticket_status(self.ticket, self.requester, "open")
            reopened = get_ticket_by_id(self.ticket)
            update_ticket_status(self.ticket, self.agent, "in_progress")
            in_progress = get_ticket_by_id(self.ticket)
            update_ticket_status(self.ticket, self.agent, "closed")
            closed_again = get_ticket_by_id(self.ticket)

        self.assertEqual((closed_once["closed_at"], closed_once["updated_at"]), (times[0], times[0]))
        self.assertEqual((reopened["closed_at"], reopened["updated_at"]), (None, times[1]))
        self.assertEqual((in_progress["closed_at"], in_progress["updated_at"]), (None, times[2]))
        self.assertEqual((closed_again["closed_at"], closed_again["updated_at"]), (times[3], times[3]))
        changes = [(l["old_value"], l["new_value"]) for l in get_logs_by_ticket(self.ticket)
                   if l["action"] == "status_changed"]
        self.assertEqual(changes, [("open", "closed"), ("closed", "open"),
                                   ("open", "in_progress"), ("in_progress", "closed")])

    def test_same_status_is_a_no_op(self):
        before = get_ticket_by_id(self.ticket)
        self.assertTrue(update_ticket_status(self.ticket, self.agent, "open"))
        self.assertEqual(get_ticket_by_id(self.ticket)["updated_at"], before["updated_at"])
        self.assertEqual(self.actions(self.ticket), ["ticket_created"])

    def test_requester_permissions_unchanged(self):
        with self.assertRaises(PermissionError):
            update_ticket_status(self.ticket, self.other, "closed")
        self.assertTrue(update_ticket_status(self.ticket, self.requester, "closed"))
        deactivate_user(self.agent)
        with self.assertRaises(ValueError):
            update_ticket_status(self.ticket, self.agent, "open")


class TestPriorityChanges(BackendTestCase):

    def test_repeated_and_invalid_priority_changes(self):
        self.assertTrue(update_ticket_priority(self.ticket, self.agent, "high"))
        self.assertTrue(update_ticket_priority(self.ticket, self.agent, "high"))
        self.assertTrue(update_ticket_priority(self.ticket, self.admin, "critical"))
        logs = [(l["user_id"], l["old_value"], l["new_value"]) for l in get_logs_by_ticket(self.ticket)
                if l["action"] == "priority_changed"]
        self.assertEqual(logs, [(self.agent, "low", "high"), (self.admin, "high", "critical")])
        for bad in ("HIGH", "urgent", ""):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                update_ticket_priority(self.ticket, self.agent, bad)
        with self.assertRaises(PermissionError):
            update_ticket_priority(self.ticket, self.requester, "low")
        self.assertEqual(get_ticket_by_id(self.ticket)["priority"], "critical")


class TestRollbackWhenLoggingFails(BackendTestCase):
    """If writing the activity log fails, the whole operation must be undone."""

    def failing_log(self, module):
        return patch.object(module, "_insert_log", side_effect=RuntimeError("log failure"))

    def test_status_change_rolls_back(self):
        with self.failing_log(tickets_module), self.assertRaises(RuntimeError):
            update_ticket_status(self.ticket, self.agent, "closed")
        ticket = get_ticket_by_id(self.ticket)
        self.assertEqual((ticket["status"], ticket["closed_at"]), ("open", None))

    def test_priority_change_rolls_back(self):
        with self.failing_log(tickets_module), self.assertRaises(RuntimeError):
            update_ticket_priority(self.ticket, self.agent, "critical")
        self.assertEqual(get_ticket_by_id(self.ticket)["priority"], "low")

    def test_assignment_rolls_back(self):
        with self.failing_log(tickets_module), self.assertRaises(RuntimeError):
            assign_ticket(self.ticket, self.admin, self.agent)
        self.assertIsNone(get_ticket_by_id(self.ticket)["assigned_to"])

    def test_comment_rolls_back(self):
        before = get_ticket_by_id(self.ticket)
        with self.failing_log(comments_module), self.assertRaises(RuntimeError):
            add_comment(self.ticket, self.agent, "First reply")
        after = get_ticket_by_id(self.ticket)
        self.assertEqual(get_comments_by_ticket(self.ticket), [])
        self.assertIsNone(after["first_response_at"])
        self.assertEqual(after["updated_at"], before["updated_at"])
        self.assertEqual(self.count("activity_logs"), 1)


# ---------------------------------------------------------------- comments

class TestComments(BackendTestCase):

    def test_blank_comments_rejected(self):
        for content in ("", "   ", "\n\t", None):
            with self.subTest(content=content), self.assertRaises(ValueError):
                add_comment(self.ticket, self.agent, content)
        self.assertEqual(self.count("comments"), 0)

    def test_unicode_multiline_comment_stored_and_logged(self):
        text = "Merhaba,\nyazıcı ÇALIŞIYOR artık.\n— İyi günler 👍"
        comment_id = add_comment(self.ticket, self.requester, f"  {text}  ")
        stored = get_comments_by_ticket(self.ticket)[0]
        self.assertEqual((stored["id"], stored["content"], stored["user_id"]),
                         (comment_id, text, self.requester))
        log = get_logs_by_ticket(self.ticket)[-1]
        self.assertEqual((log["action"], log["user_id"], log["new_value"]),
                         ("comment_added", self.requester, text))

    def test_inactive_and_unauthorised_commenters(self):
        deactivate_user(self.agent)
        with self.assertRaises(ValueError):
            add_comment(self.ticket, self.agent, "Hi")
        with self.assertRaises(ValueError):
            add_comment(self.ticket, 9999, "Hi")
        with self.assertRaises(PermissionError):
            add_comment(self.ticket, self.other, "Hi")
        self.assertEqual(self.count("comments"), 0)

    def test_first_response_only_from_first_staff_comment(self):
        times = ["2026-12-01T10:00:00+00:00", "2026-12-01T10:05:00+00:00",
                 "2026-12-01T10:20:00+00:00", "2026-12-01T10:30:00+00:00"]
        with patch.object(comments_module, "_now", side_effect=times):
            add_comment(self.ticket, self.requester, "Any news?")       # requester first
            add_comment(self.ticket, self.agent, "On it")               # first staff reply
            add_comment(self.ticket, self.admin, "Escalated")           # later staff reply
            add_comment(self.ticket, self.requester, "Thanks")
        ticket = get_ticket_by_id(self.ticket)
        self.assertEqual(ticket["first_response_at"], times[1])
        self.assertEqual(ticket["updated_at"], times[3])
        self.assertEqual(self.actions(self.ticket).count("comment_added"), 4)

    def test_admin_reply_counts_as_first_response(self):
        add_comment(self.ticket, self.admin, "Admin here")
        self.assertIsNotNone(get_ticket_by_id(self.ticket)["first_response_at"])

    def test_first_response_survives_reopen(self):
        add_comment(self.ticket, self.agent, "Reply")
        first = get_ticket_by_id(self.ticket)["first_response_at"]
        update_ticket_status(self.ticket, self.agent, "closed")
        update_ticket_status(self.ticket, self.requester, "open")
        add_comment(self.ticket, self.agent2, "Reply after reopen")
        self.assertEqual(get_ticket_by_id(self.ticket)["first_response_at"], first)

    def test_comment_visibility(self):
        add_comment(self.ticket, self.agent, "Reply")
        self.assertEqual(len(get_comments_for_user(self.ticket, self.requester)), 1)
        self.assertEqual(len(get_comments_for_user(self.ticket, self.agent2)), 1)
        with self.assertRaises(PermissionError):
            get_comments_for_user(self.ticket, self.other)


# ---------------------------------------------------------------- activity logs

class TestActivityLogs(BackendTestCase):

    def test_complete_history_values(self):
        assign_ticket(self.ticket, self.admin, self.agent)
        update_ticket_status(self.ticket, self.agent, "in_progress")
        update_ticket_priority(self.ticket, self.agent, "high")
        add_comment(self.ticket, self.agent, "Working on it")
        update_ticket_status(self.ticket, self.agent, "closed")
        logs = get_logs_by_ticket(self.ticket)
        self.assertEqual([(l["ticket_id"], l["user_id"], l["action"], l["old_value"], l["new_value"])
                          for l in logs], [
            (self.ticket, self.requester, "ticket_created", None, "open"),
            (self.ticket, self.admin, "ticket_assigned", None, str(self.agent)),
            (self.ticket, self.agent, "status_changed", "open", "in_progress"),
            (self.ticket, self.agent, "priority_changed", "low", "high"),
            (self.ticket, self.agent, "comment_added", None, "Working on it"),
            (self.ticket, self.agent, "status_changed", "in_progress", "closed"),
        ])
        stamps = [l["created_at"] for l in logs]
        self.assertEqual(stamps, sorted(stamps))

    def test_ordering_by_time_then_id(self):
        connection = database.get_connection()
        try:
            late = _insert_log(connection, self.ticket, self.agent, "ticket_updated",
                               created_at="2030-01-01T10:00:00+00:00")
            early = _insert_log(connection, self.ticket, self.agent, "ticket_updated",
                                created_at="2029-01-01T10:00:00+00:00")
            tie_a = _insert_log(connection, self.ticket, self.agent, "comment_added",
                                created_at="2031-01-01T10:00:00+00:00")
            tie_b = _insert_log(connection, self.ticket, self.agent, "status_changed",
                                created_at="2031-01-01T10:00:00+00:00")
            connection.commit()
        finally:
            connection.close()
        expected_tail = [early, late, tie_a, tie_b]
        self.assertEqual([l["id"] for l in get_logs_by_ticket(self.ticket)][-4:], expected_tail)
        self.assertEqual([l["id"] for l in get_logs_for_user(self.ticket, self.requester)][-4:],
                         expected_tail)
        self.assertEqual([l["id"] for l in get_visible_logs(self.agent)][-4:], expected_tail)

    def test_invalid_action_is_rejected_without_writing(self):
        connection = database.get_connection()
        try:
            with self.assertRaises(ValueError):
                _insert_log(connection, self.ticket, self.agent, "ticket_deleted")
            connection.commit()
        finally:
            connection.close()
        self.assertEqual(self.count("activity_logs"), 1)

    def test_visibility_rules(self):
        other_ticket = create_ticket(self.other, "Other", "d", "other", "low")
        with self.assertRaises(PermissionError):
            get_logs_for_user(other_ticket, self.requester)
        with self.assertRaises(ValueError):
            get_logs_for_user(self.ticket, 9999)
        with self.assertRaises(ValueError):
            get_logs_for_user(9999, self.agent)
        self.assertEqual({l["ticket_id"] for l in get_visible_logs(self.requester)}, {self.ticket})
        self.assertEqual({l["ticket_id"] for l in get_visible_logs(self.admin)},
                         {self.ticket, other_ticket})
        with self.assertRaises(ValueError):
            get_visible_logs(9999)

    def test_failed_operations_leave_no_logs(self):
        before = self.count("activity_logs")
        for operation in (
            lambda: update_ticket_status(self.ticket, self.agent, "deleted"),
            lambda: update_ticket_priority(self.ticket, self.requester, "high"),
            lambda: assign_ticket(self.ticket, self.admin, self.requester),
            lambda: add_comment(self.ticket, self.other, "Not mine"),
            lambda: create_ticket(self.requester, "t", "d", "bogus"),
        ):
            with self.assertRaises((ValueError, PermissionError)):
                operation()
        self.assertEqual(self.count("activity_logs"), before)


if __name__ == "__main__":
    unittest.main()
