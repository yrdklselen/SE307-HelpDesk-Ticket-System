from database import init_db
from src.users import create_user, get_user_by_username


DEMO_USERS = [
    ("demo_admin", "DemoAdmin123!", "admin"),
    ("demo_agent1", "DemoAgent123!", "agent"),
    ("demo_agent2", "DemoAgent123!", "agent"),
    ("demo_requester1", "DemoUser123!", "requester"),
    ("demo_requester2", "DemoUser123!", "requester"),
    ("demo_requester3", "DemoUser123!", "requester"),
]


def seed_users():
    created_count = 0
    skipped_count = 0

    for username, password, role in DEMO_USERS:

        if get_user_by_username(username) is not None:
            print(f"Skipped: {username} already exists.")
            skipped_count += 1
            continue

        user_id = create_user(username, password, role)

        print(f"Created: {username} | Role: {role} | ID: {user_id}")
        created_count += 1

    print("\n--- Seeding Summary ---")
    print(f"Created users: {created_count}")
    print(f"Skipped users: {skipped_count}")


def main():
    init_db()
    seed_users()


if __name__ == "__main__":
    main()