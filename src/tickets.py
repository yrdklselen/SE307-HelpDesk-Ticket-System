from database import get_connection
from activity_log import log_activity

def create_ticket(user_id, title, description, priority="medium"):
    title = title.strip()
    if not title or not description:
        return None

    connection = get_connection()
    try:
        cursor = connection.execute("""
            INSERT INTO tickets (user_id, title, description, status, priority)
            VALUES (?, ?, ?, 'open', ?)
        """, (user_id, title, description, priority))
        connection.commit()
        ticket_id = cursor.lastrowid
    finally:
        connection.close()

    log_activity(user_id, ticket_id, "ticket_created", title)
    return ticket_id

def get_ticket_by_id(ticket_id):
    connection = get_connection()
    try:
        cursor = connection.execute("""
            SELECT id, user_id, title, description, status, priority, assigned_to, created_at
            FROM tickets WHERE id = ?
        """, (ticket_id,))
        return cursor.fetchone()
    finally:
        connection.close()

def get_all_tickets(status=None, priority=None, search=None):
    connection = get_connection()
    try:
        query = "SELECT * FROM tickets WHERE 1=1"
        params = []
        if status:
            query += " AND status = ?"
            params.append(status)
        if priority:
            query += " AND priority = ?"
            params.append(priority)
        if search:
            query += " AND (title LIKE ? OR description LIKE ?)"
            params.extend([f"%{search}%", f"%{search}%"])
        cursor = connection.execute(query, params)
        return cursor.fetchall()
    finally:
        connection.close()

def update_ticket_status(ticket_id, user_id, new_status):
    connection = get_connection()
    try:
        cursor = connection.execute("""
            UPDATE tickets SET status = ? WHERE id = ?
        """, (new_status, ticket_id))
        connection.commit()
        success = cursor.rowcount > 0
    finally:
        connection.close()

    if success:
        log_activity(user_id, ticket_id, "status_changed", new_status)
    return success

def assign_ticket(ticket_id, user_id, assigned_to):
    connection = get_connection()
    try:
        cursor = connection.execute("""
            UPDATE tickets SET assigned_to = ? WHERE id = ?
        """, (assigned_to, ticket_id))
        connection.commit()
        success = cursor.rowcount > 0
    finally:
        connection.close()

    if success:
        log_activity(user_id, ticket_id, "ticket_assigned", str(assigned_to))
    return success