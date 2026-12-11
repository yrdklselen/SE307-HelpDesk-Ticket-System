from datetime import datetime, timezone
from database import get_connection
from src.activity_log import _insert_log

def _now():
    return datetime.now(timezone.utc).isoformat()

def add_comment(ticket_id, user_id, content):
    content = (content or "").strip()
    if not content:
        raise ValueError("Yorum bos olamaz.")
    now = _now()
    connection = get_connection()
    try:
        ticket = connection.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
        if ticket is None:
            raise ValueError("Ticket bulunamadi.")
        # Kapali ticket'a yorum yok
        if ticket["status"] == "closed":
            raise ValueError("Kapali ticket'a yorum yapilamaz.")

        user = connection.execute("SELECT id, role, is_active FROM users WHERE id = ?", (user_id,)).fetchone()
        if user is None or not user["is_active"]:
            raise ValueError("Yorum yapan kullanici bulunamadi veya pasif.")
        # Yetki: requester sadece kendi ticket'ina, agent/admin her ticket'a
        if user["role"] == "requester" and ticket["created_by"] != user_id:
            raise PermissionError("Bu ticket'a yorum yapma yetkin yok.")

        cursor = connection.execute("""
            INSERT INTO comments (ticket_id, user_id, content, created_at)
            VALUES (?, ?, ?, ?)
        """, (ticket_id, user_id, content, now))
        comment_id = cursor.lastrowid

        # Ilk agent/admin yorumu -> first_response_at (Furkan'in istatistigi icin)
        if ticket["first_response_at"] is None and user["role"] in ("agent", "admin"):
            connection.execute("""
                UPDATE tickets SET first_response_at = ?, updated_at = ? WHERE id = ?
            """, (now, now, ticket_id))

        # AYNI TRANSACTION: yorum + log birlikte
        _insert_log(connection, ticket_id, user_id, "comment_added", old_value=None, new_value=content, created_at=now)
        connection.commit()
        return comment_id
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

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