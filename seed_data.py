
from datetime import datetime, timedelta, timezone

from database import get_connection, init_db
from src.users import (
    create_user,
    get_user_by_username,
    authenticate_user,
)
from src.activity_log import _insert_log


# Synthetic accounts for local demonstration only.
DEMO_USERS = [
    ("demo_admin", "DemoAdmin123!", "admin"),
    ("demo_agent1", "DemoAgent123!", "agent"),
    ("demo_agent2", "DemoAgent123!", "agent"),
    ("demo_requester1", "DemoUser123!", "requester"),
    ("demo_requester2", "DemoUser123!", "requester"),
    ("demo_requester3", "DemoUser123!", "requester"),
]


# Historical demo tickets for dashboard and statistics.
DEMO_TICKETS = [
    {
        "title": "[Seed] VPN baglantisi sik sik kopuyor",
        "description": "VPN connection drops repeatedly.",
        "category": "network",
        "priority": "high",
        "status": "closed",
        "creator": "demo_requester1",
        "agent": "demo_agent1",
        "age_hours": 52,
        "response_minutes": 25,
        "resolution_minutes": 240,
        "requester_comment": "The problem occurs every ten minutes.",
        "agent_comment": "VPN configuration has been corrected.",
    },
    {
        "title": "[Seed] Raporlama ekraninda zaman asimi hatasi",
        "description": "The reporting page returns a timeout error.",
        "category": "software",
        "priority": "medium",
        "status": "in_progress",
        "creator": "demo_requester2",
        "agent": "demo_agent2",
        "age_hours": 30,
        "response_minutes": 40,
        "resolution_minutes": None,
        "requester_comment": None,
        "agent_comment": "The reporting service is being investigated.",
    },
    {
        "title": "[Seed] Yeni personel hesap aktivasyonu",
        "description": "A new employee account needs activation.",
        "category": "account",
        "priority": "low",
        "status": "open",
        "creator": "demo_requester1",
        "agent": None,
        "age_hours": 12,
        "response_minutes": None,
        "resolution_minutes": None,
        "requester_comment": None,
        "agent_comment": None,
    },
    {
        "title": "[Seed] Ana sunucu disk alani kritik seviyede",
        "description": "Available server disk space is below five percent.",
        "category": "hardware",
        "priority": "critical",
        "status": "closed",
        "creator": "demo_admin",
        "agent": "demo_agent1",
        "age_hours": 72,
        "response_minutes": 15,
        "resolution_minutes": 120,
        "requester_comment": None,
        "agent_comment": "Disk space has been increased.",
    },
    {
        "title": "[Seed] Yazici kuyrugu takili kaldi",
        "description": "Print jobs are stuck in the printer queue.",
        "category": "other",
        "priority": "low",
        "status": "open",
        "creator": "demo_requester2",
        "agent": "demo_agent2",
        "age_hours": 3,
        "response_minutes": None,
        "resolution_minutes": None,
        "requester_comment": None,
        "agent_comment": None,
    },
    {
        "title": "[Seed] Email login failure",
        "description": "The employee cannot access the email account.",
        "category": "account",
        "priority": "high",
        "status": "in_progress",
        "creator": "demo_requester3",
        "agent": "demo_agent2",
        "age_hours": 18,
        "response_minutes": 35,
        "resolution_minutes": None,
        "requester_comment": None,
        "agent_comment": "Account permissions are being checked.",
    },
    {
        "title": "[Seed] Laptop battery problem",
        "description": "The laptop battery drains unusually quickly.",
        "category": "hardware",
        "priority": "medium",
        "status": "closed",
        "creator": "demo_requester3",
        "agent": "demo_agent1",
        "age_hours": 96,
        "response_minutes": 60,
        "resolution_minutes": 360,
        "requester_comment": "The battery lasts less than one hour.",
        "agent_comment": "The faulty battery has been replaced.",
    },
    {
        "title": "[Seed] Software installation request",
        "description": "A development application needs installation.",
        "category": "software",
        "priority": "low",
        "status": "open",
        "creator": "demo_requester2",
        "agent": None,
        "age_hours": 5,
        "response_minutes": None,
        "resolution_minutes": None,
        "requester_comment": None,
        "agent_comment": None,
    },
    {
        "title": "[Seed] Office network outage",
        "description": "Multiple workstations cannot access the network.",
        "category": "network",
        "priority": "critical",
        "status": "in_progress",
        "creator": "demo_requester1",
        "agent": "demo_agent1",
        "age_hours": 8,
        "response_minutes": 10,
        "resolution_minutes": None,
        "requester_comment": None,
        "agent_comment": "The network switch is being inspected.",
    },
    {
        "title": "[Seed] Meeting room equipment request",
        "description": "A replacement presentation cable is required.",
        "category": "other",
        "priority": "medium",
        "status": "open",
        "creator": "demo_requester3",
        "agent": None,
        "age_hours": 2,
        "response_minutes": None,
        "resolution_minutes": None,
        "requester_comment": None,
        "agent_comment": None,
    },
]


def seed_users():
    user_map = {}
    created_count = 0
    skipped_count = 0

    for username, password, role in DEMO_USERS:
        user = get_user_by_username(username)

        if user is None:
            user_id = create_user(username, password, role)
            created_count += 1
            print(f"Created user: {username} | Role: {role}")

        else:
            if user["role"] != role or not user["is_active"]:
                raise ValueError(
                    f"Existing demo user is incompatible: {username}"
                )

            user_id = user["id"]
            skipped_count += 1

        if authenticate_user(username, password) is None:
            raise ValueError(
                f"Demo authentication failed: {username}"
            )

        user_map[username] = user_id

    return user_map, created_count, skipped_count


def insert_demo_comment(
    connection,
    ticket_id,
    user_id,
    content,
    created_at,
):
    timestamp = created_at.isoformat()

    connection.execute(
        """
        INSERT INTO comments (
            ticket_id, user_id, content, created_at
        )
        VALUES (?, ?, ?, ?)
        """,
        (ticket_id, user_id, content, timestamp),
    )

    _insert_log(
        connection,
        ticket_id,
        user_id,
        "comment_added",
        new_value=content,
        created_at=timestamp,
    )


def seed_tickets(user_map):
    connection = get_connection()

    created_tickets = 0
    skipped_tickets = 0
    created_comments = 0

    try:
        connection.execute("BEGIN IMMEDIATE")

        now = datetime.now(timezone.utc)
        admin_id = user_map["demo_admin"]

        for item in DEMO_TICKETS:
            creator_id = user_map[item["creator"]]

            existing = connection.execute(
                """
                SELECT id FROM tickets
                WHERE title = ?
                """,
                (item["title"],),
            ).fetchone()

            if existing is not None:
                skipped_tickets += 1
                print(f"Skipped ticket: {item['title']}")
                continue

            agent_id = (
                user_map[item["agent"]]
                if item["agent"]
                else None
            )

            created_at = now - timedelta(
                hours=item["age_hours"]
            )

            assigned_at = (
                created_at + timedelta(minutes=2)
                if agent_id is not None
                else None
            )

            response_at = (
                created_at + timedelta(
                    minutes=item["response_minutes"]
                )
                if item["response_minutes"] is not None
                else None
            )

            closed_at = (
                created_at + timedelta(
                    minutes=item["resolution_minutes"]
                )
                if item["resolution_minutes"] is not None
                else None
            )

            progress_at = (
                created_at + timedelta(minutes=3)
                if item["status"] in ("in_progress", "closed")
                else None
            )

            requester_comment_at = (
                created_at + timedelta(minutes=5)
                if item["requester_comment"]
                else None
            )

            updated_at = max(
                timestamp
                for timestamp in (
                    created_at,
                    assigned_at,
                    response_at,
                    closed_at,
                    progress_at,
                    requester_comment_at,
                )
                if timestamp is not None
            )

            cursor = connection.execute(
                """
                INSERT INTO tickets (
                    title,
                    description,
                    category,
                    priority,
                    status,
                    created_by,
                    assigned_to,
                    created_at,
                    updated_at,
                    first_response_at,
                    closed_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item["title"],
                    item["description"],
                    item["category"],
                    item["priority"],
                    item["status"],
                    creator_id,
                    agent_id,
                    created_at.isoformat(),
                    updated_at.isoformat(),
                    response_at.isoformat()
                    if response_at else None,
                    closed_at.isoformat()
                    if closed_at else None,
                ),
            )

            ticket_id = cursor.lastrowid

            # Ticket creation history.
            _insert_log(
                connection,
                ticket_id,
                creator_id,
                "ticket_created",
                new_value="open",
                created_at=created_at.isoformat(),
            )

            # Ticket assignment history.
            if agent_id is not None:
                _insert_log(
                    connection,
                    ticket_id,
                    admin_id,
                    "ticket_assigned",
                    new_value=str(agent_id),
                    created_at=assigned_at.isoformat(),
                )

            # Open -> In progress.
            if progress_at is not None:
                _insert_log(
                    connection,
                    ticket_id,
                    agent_id,
                    "status_changed",
                    old_value="open",
                    new_value="in_progress",
                    created_at=progress_at.isoformat(),
                )

            # Requester comment.
            if item["requester_comment"]:
                insert_demo_comment(
                    connection,
                    ticket_id,
                    creator_id,
                    item["requester_comment"],
                    requester_comment_at,
                )
                created_comments += 1

            # First agent response.
            if item["agent_comment"]:
                insert_demo_comment(
                    connection,
                    ticket_id,
                    agent_id,
                    item["agent_comment"],
                    response_at,
                )
                created_comments += 1

            # In progress -> Closed.
            if closed_at is not None:
                _insert_log(
                    connection,
                    ticket_id,
                    agent_id,
                    "status_changed",
                    old_value="in_progress",
                    new_value="closed",
                    created_at=closed_at.isoformat(),
                )

            created_tickets += 1
            print(f"Created ticket: {item['title']}")

        connection.commit()

        return (
            created_tickets,
            skipped_tickets,
            created_comments,
        )

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def print_database_summary():
    connection = get_connection()

    try:
        print("\n--- Database Summary ---")

        for table in (
            "users",
            "tickets",
            "comments",
            "activity_logs",
        ):
            count = connection.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

            print(f"Total {table}: {count}")

        print("\n--- Tickets by Status ---")

        rows = connection.execute(
            """
            SELECT status, COUNT(*) AS total
            FROM tickets
            GROUP BY status
            ORDER BY status
            """
        ).fetchall()

        for row in rows:
            print(f"{row['status']}: {row['total']}")

    finally:
        connection.close()


def seed():
    init_db()

    user_map, created_users, skipped_users = seed_users()

    (
        created_tickets,
        skipped_tickets,
        created_comments,
    ) = seed_tickets(user_map)

    print("\n--- Seeding Summary ---")
    print(f"Created users: {created_users}")
    print(f"Skipped users: {skipped_users}")
    print(f"Created tickets: {created_tickets}")
    print(f"Skipped tickets: {skipped_tickets}")
    print(f"Created comments: {created_comments}")

    print_database_summary()


def main():
    seed()


if __name__ == "__main__":
    main()
