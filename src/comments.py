from database import get_connection
from activity_log import log_activity

def add_comment(ticket_id, user_id, content):
    content = content.strip()
    if not content:
        return None

    connection = get_connection()
    try:
        cursor = connection.execute("""
            INSERT INTO comments (ticket_id, user_id, content)
            VALUES (?, ?, ?)
        """, (ticket_id, user_id, content))
        connection.commit()
        comment_id = cursor.lastrowid
    finally:
        connection.close()

    log_activity(user_id, ticket_id, "comment_added", content)
    return comment_id

def get_comments_by_ticket(ticket_id):
    connection = get_connection()
    try:
        cursor = connection.execute("""
            SELECT id, ticket_id, user_id, content, created_at
            FROM comments WHERE ticket_id = ?
            ORDER BY created_at ASC
        """, (ticket_id,))
        return cursor.fetchall()
    finally:
        connection.close()

def delete_comment(comment_id):
    connection = get_connection()
    try:
        cursor = connection.execute("DELETE FROM comments WHERE id = ?", (comment_id,))
        connection.commit()
        return cursor.rowcount > 0
    finally:
        connection.close()