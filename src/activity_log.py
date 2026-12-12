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