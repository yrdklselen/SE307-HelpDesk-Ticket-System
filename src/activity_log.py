from datetime import datetime, timezone
from database import get_connection

# Must match the CHECK constraint on activity_logs.action in database.py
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
    """Ayni connection icinde log yazar. Commit/rollback/close yapmaz - cagiran yapar.
    Boylece ticket/yorum islemi ve log kaydi tek bir transaction icinde kalir."""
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
            ORDER BY created_at ASC, id ASC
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
            ORDER BY created_at ASC, id ASC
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
            ORDER BY created_at ASC, id ASC
        """)
        return cursor.fetchall()
    finally:
        connection.close()

def get_logs_for_user(ticket_id, requesting_user_id):
    """Selenur icin: requester sadece kendi ticket'inin loglarini gorebilir."""
    connection = get_connection()
    try:
        user = connection.execute("SELECT id, role FROM users WHERE id = ?", (requesting_user_id,)).fetchone()
        if user is None:
            raise ValueError("Kullanici bulunamadi.")
        ticket = connection.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
        if ticket is None:
            raise ValueError("Ticket bulunamadi.")
        if user["role"] == "requester" and ticket["created_by"] != requesting_user_id:
            raise PermissionError("Bu ticket'in kayitlarini goruntuleme yetkin yok.")
        cursor = connection.execute("""
            SELECT id, ticket_id, user_id, action, old_value, new_value, created_at
            FROM activity_logs WHERE ticket_id = ? ORDER BY created_at ASC
        """, (ticket_id,))
        return cursor.fetchall()
    finally:
        connection.close()

def get_visible_logs(requesting_user_id):
    """Requester -> sadece kendi ticket'larinin loglari, agent/admin -> hepsi."""
    connection = get_connection()
    try:
        user = connection.execute("SELECT id, role FROM users WHERE id = ?", (requesting_user_id,)).fetchone()
        if user is None:
            raise ValueError("Kullanici bulunamadi.")
        if user["role"] == "requester":
            cursor = connection.execute("""
                SELECT a.id, a.ticket_id, a.user_id, a.action, a.old_value, a.new_value, a.created_at
                FROM activity_logs a JOIN tickets t ON a.ticket_id = t.id
                WHERE t.created_by = ? ORDER BY a.created_at ASC
            """, (requesting_user_id,))
            return cursor.fetchall()
        cursor = connection.execute("SELECT id, ticket_id, user_id, action, old_value, new_value, created_at FROM activity_logs ORDER BY created_at ASC")
        return cursor.fetchall()
    finally:
        connection.close()
