import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

import database

from src.users import create_user, deactivate_user

from src.tickets import (
    create_ticket,
    get_ticket_by_id,
    assign_ticket,
    update_ticket_status,
)

from src.comments import (
    add_comment,
    get_comments_by_ticket,
)

from src.activity_log import get_logs_by_ticket


class TestIntegration(unittest.TestCase):

    def setUp(self):
        # Create an isolated temporary database.
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

        self.db_path = Path(self.temp_dir.name) / "test_integration.db"

        self.db_patch = patch.object(
            database, "DB_PATH", self.db_path
        )
        self.db_patch.start()
        self.addCleanup(self.db_patch.stop)

        database.init_db()

        # Create synthetic test users.
        self.requester_id = create_user(
            "test_requester", "TestPass123!", "requester"
        )

        self.other_requester_id = create_user(
            "other_requester", "TestPass123!", "requester"
        )

        self.agent_id = create_user(
            "test_agent", "TestPass123!", "agent"
        )

        self.admin_id = create_user(
            "test_admin", "TestPass123!", "admin"
        )

    def create_sample_ticket(self):
        return create_ticket(
            created_by=self.requester_id,
            title="Network connection problem",
            description="Unable to connect to the network.",
            category="network",
            priority="medium",
        )

    # TEST 1
    def test_requester_can_create_ticket(self):
        ticket_id = self.create_sample_ticket()

        self.assertIsInstance(ticket_id, int)

        ticket = get_ticket_by_id(ticket_id)

        self.assertIsNotNone(ticket)
        self.assertEqual(ticket["status"], "open")
        self.assertEqual(ticket["category"], "network")
        self.assertEqual(ticket["priority"], "medium")
        self.assertIsNone(ticket["assigned_to"])
        self.assertIsNotNone(ticket["created_at"])
        self.assertIsNotNone(ticket["updated_at"])

    # TEST 2
    def test_ticket_linked_to_correct_user(self):
        ticket_id = self.create_sample_ticket()
        ticket = get_ticket_by_id(ticket_id)

        self.assertEqual(
            ticket["created_by"], self.requester_id
        )

    # TEST 3
    def test_ticket_creation_generates_activity_log(self):
        ticket_id = self.create_sample_ticket()
        logs = get_logs_by_ticket(ticket_id)

        self.assertEqual(len(logs), 1)
        self.assertEqual(logs[0]["action"], "ticket_created")
        self.assertEqual(logs[0]["user_id"], self.requester_id)
        self.assertEqual(logs[0]["new_value"], "open")

    # TEST 4
    def test_assign_ticket_to_active_agent(self):
        ticket_id = self.create_sample_ticket()

        result = assign_ticket(
            ticket_id, self.admin_id, self.agent_id
        )

        self.assertTrue(result)

        ticket = get_ticket_by_id(ticket_id)

        self.assertEqual(
            ticket["assigned_to"], self.agent_id
        )

    # TEST 5
    def test_cannot_assign_ticket_to_inactive_agent(self):
        ticket_id = self.create_sample_ticket()

        deactivate_user(self.agent_id)

        with self.assertRaises(ValueError):
            assign_ticket(
                ticket_id, self.admin_id, self.agent_id
            )

        ticket = get_ticket_by_id(ticket_id)

        self.assertIsNone(ticket["assigned_to"])

    # TEST 6
    def test_requester_cannot_assign_ticket(self):
        ticket_id = self.create_sample_ticket()

        with self.assertRaises(PermissionError):
            assign_ticket(
                ticket_id, self.requester_id, self.agent_id
            )

        ticket = get_ticket_by_id(ticket_id)

        self.assertIsNone(ticket["assigned_to"])

    # TEST 7
    def test_agent_can_add_comment(self):
        ticket_id = self.create_sample_ticket()

        assign_ticket(
            ticket_id, self.admin_id, self.agent_id
        )

        comment_id = add_comment(
            ticket_id,
            self.agent_id,
            "We are investigating the issue.",
        )

        comments = get_comments_by_ticket(ticket_id)

        self.assertEqual(len(comments), 1)
        self.assertEqual(comments[0]["id"], comment_id)
        self.assertEqual(comments[0]["user_id"], self.agent_id)
        self.assertEqual(
            comments[0]["content"],
            "We are investigating the issue.",
        )

    # TEST 8
    def test_first_response_timestamp_is_recorded(self):
        ticket_id = self.create_sample_ticket()

        ticket = get_ticket_by_id(ticket_id)

        self.assertIsNone(ticket["first_response_at"])

        # Requester comments must not count as staff responses.
        add_comment(
            ticket_id,
            self.requester_id,
            "The problem is still occurring.",
        )

        ticket = get_ticket_by_id(ticket_id)
        self.assertIsNone(ticket["first_response_at"])

        add_comment(
            ticket_id,
            self.agent_id,
            "We received your request.",
        )

        ticket = get_ticket_by_id(ticket_id)

        self.assertIsNotNone(ticket["first_response_at"])

        comments = get_comments_by_ticket(ticket_id)

        self.assertEqual(
            ticket["first_response_at"],
            comments[-1]["created_at"],
        )

    # TEST 9
    def test_second_response_does_not_overwrite_first_response(self):
        ticket_id = self.create_sample_ticket()

        add_comment(
            ticket_id,
            self.agent_id,
            "First response.",
        )

        first_response = get_ticket_by_id(
            ticket_id
        )["first_response_at"]

        self.assertIsNotNone(first_response)

        add_comment(
            ticket_id,
            self.agent_id,
            "Second response.",
        )

        current_response = get_ticket_by_id(
            ticket_id
        )["first_response_at"]

        self.assertEqual(first_response, current_response)

    # TEST 10
    def test_ticket_can_be_closed(self):
        ticket_id = self.create_sample_ticket()

        assign_ticket(
            ticket_id, self.admin_id, self.agent_id
        )

        update_ticket_status(
            ticket_id, self.agent_id, "in_progress"
        )

        result = update_ticket_status(
            ticket_id, self.agent_id, "closed"
        )

        self.assertTrue(result)

        ticket = get_ticket_by_id(ticket_id)

        self.assertEqual(ticket["status"], "closed")
        self.assertIsNotNone(ticket["closed_at"])

    # TEST 11
    def test_cannot_comment_on_closed_ticket(self):
        ticket_id = self.create_sample_ticket()

        update_ticket_status(
            ticket_id, self.admin_id, "closed"
        )

        with self.assertRaises(ValueError):
            add_comment(
                ticket_id,
                self.agent_id,
                "Comment after closure.",
            )

        comments = get_comments_by_ticket(ticket_id)

        self.assertEqual(len(comments), 0)

    # TEST 12
    def test_requester_cannot_comment_on_another_users_ticket(self):
        ticket_id = self.create_sample_ticket()

        with self.assertRaises(PermissionError):
            add_comment(
                ticket_id,
                self.other_requester_id,
                "Unauthorized comment.",
            )

        comments = get_comments_by_ticket(ticket_id)

        self.assertEqual(len(comments), 0)

    # TEST 13
    def test_complete_ticket_activity_history(self):
        ticket_id = self.create_sample_ticket()

        assign_ticket(
            ticket_id, self.admin_id, self.agent_id
        )

        update_ticket_status(
            ticket_id, self.agent_id, "in_progress"
        )

        add_comment(
            ticket_id,
            self.agent_id,
            "The issue has been resolved.",
        )

        update_ticket_status(
            ticket_id, self.agent_id, "closed"
        )

        logs = get_logs_by_ticket(ticket_id)

        actions = [log["action"] for log in logs]

        expected_actions = [
            "ticket_created",
            "ticket_assigned",
            "status_changed",
            "comment_added",
            "status_changed",
        ]

        self.assertEqual(actions, expected_actions)

        self.assertEqual(logs[2]["old_value"], "open")
        self.assertEqual(logs[2]["new_value"], "in_progress")

        self.assertEqual(logs[-1]["old_value"], "in_progress")
        self.assertEqual(logs[-1]["new_value"], "closed")

    # TEST 14
    def test_ticket_creation_rollback_on_log_failure(self):

        with patch(
            "src.tickets._insert_log",
            side_effect=RuntimeError("Simulated log failure"),
        ):
            with self.assertRaises(RuntimeError):
                self.create_sample_ticket()

        connection = database.get_connection()

        try:
            ticket_count = connection.execute(
                "SELECT COUNT(*) FROM tickets"
            ).fetchone()[0]

            log_count = connection.execute(
                "SELECT COUNT(*) FROM activity_logs"
            ).fetchone()[0]

            self.assertEqual(ticket_count, 0)
            self.assertEqual(log_count, 0)

        finally:
            connection.close()


if __name__ == "__main__":
    unittest.main()