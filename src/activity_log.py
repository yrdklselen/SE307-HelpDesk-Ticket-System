from datetime import datetime, timezone
from database import get_connection

VALID_ACTIONS = (
    "ticket_created",
    "ticket_updated",
    "ticket_assigned",
    "status_changed",
    "priority_changed",
    "comment_added",
)

def _now():
    return datetime.now(timezone.utc).isoformat()

def _insert_log(connection, ticket_id, user_id, action, old_value=None, new_value=None, created_at=None):
    """Ayni connection icinde log yazar. Commit/close yapmaz - cagiran yapar."""
    if action not in VALID_ACTIONS:
        raise ValueError(f"Gecersiz action: {action}")
    if created_at is None:
        created_at = _now()
    cursor = connection.execute("""
        INSERT INTO activity_logs (ticket_id, user_id, action, old_value, new_value, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (ticket_id, user_id, action, old_value, new_value, created_at))
    return cursor.lastrowid

def log_activity(user_id, ticket_id, action, old_value=None, new_value=None, connection=None):
    """Tek basina kullanilirsa kendi baglantisini acar. Transaction icinde cagrilirsa disaridan gelen connection kullanilir."""
    owns_connection = connection is None
    if owns_connection:
        connection = get_connection()
    try:
        log_id = _insert_log(connection, ticket_id, user_id, action, old_value, new_value)
        if owns_connection:
            connection.commit()
        return log_id
    finally:
        if owns_connection:
            connection.close()

def get_logs_by_ticket(ticket_id):
    connection = get_connection()
    try:
        cursor = connection.execute("""
            SELECT id, ticket_id, user_id, action, old_value, new_value, created_at
            FROM activity_logs
            WHERE ticket_id = ?
            ORDER BY created_at ASC
        """, (ticket_id,))
        return cursor.fetchall()
    finally:
        connection.close()

def get_logs_by_user(user_id):
    connection = get_connection()
    try:
        cursor = connection.execute("""
            SELECT id, ticket_id, user_id, action, old_value, new_value, created_at
            FROM activity_logs
            WHERE user_id = ?
            ORDER BY created_at ASC
        """, (user_id,))
        return cursor.fetchall()
    finally:
        connection.close()

def get_all_logs():
    connection = get_connection()
    try:
        cursor = connection.execute("""
            SELECT id, ticket_id, user_id, action, old_value, new_value, created_at
            FROM activity_logs
            ORDER BY created_at ASC
        """)
        return cursor.fetchall()
    finally:
        connection.close()