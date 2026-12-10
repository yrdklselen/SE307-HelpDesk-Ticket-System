from database import get_connection

def log_activity(user_id, ticket_id, action, details=None):
    connection = get_connection()
    try:
        cursor = connection.execute("""
            INSERT INTO activity_logs (user_id, ticket_id, action, details)
            VALUES (?, ?, ?, ?)
        """, (user_id, ticket_id, action, details))
        connection.commit()
        return cursor.lastrowid
    finally:
        connection.close()

def get_logs_by_ticket(ticket_id):
    connection = get_connection()
    try:
        cursor = connection.execute("""
            SELECT id, user_id, ticket_id, action, details, created_at
            FROM activity_logs
            WHERE ticket_id = ?
            ORDER BY created_at DESC
        """, (ticket_id,))
        return cursor.fetchall()
    finally:
        connection.close()

def get_all_logs():
    connection = get_connection()
    try:
        cursor = connection.execute("""
            SELECT id, user_id, ticket_id, action, details, created_at
            FROM activity_logs
            ORDER BY created_at DESC
        """)
        return cursor.fetchall()
    finally:
        connection.close()