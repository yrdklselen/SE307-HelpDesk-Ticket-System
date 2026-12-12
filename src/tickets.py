from datetime import datetime, timezone
from database import get_connection
from src.activity_log import _insert_log

VALID_CATEGORIES = ("hardware", "software", "network", "account", "other")
VALID_PRIORITIES = ("low", "medium", "high", "critical")
VALID_STATUSES = ("open", "in_progress", "closed")

# Yagmur'un 3. maddesi: durum gecis kurali
# closed -> sadece open'a donebilir (yeniden acma), dogrudan in_progress'a gidemez
ALLOWED_TRANSITIONS = {
    "open": {"in_progress", "closed"},
    "in_progress": {"open", "closed"},
    "closed": {"open"},
}

def _now():
    return datetime.now(timezone.utc).isoformat()

def _get_auto_priority(title, description, category):
    """Furkan'in modulu icin entegrasyon noktasi (Yagmur'un 4. maddesi).
    Furkan'in fonksiyonu yoksa / hata verirse varsayilan medium doner, sistem cökmez."""
    try:
        from src.auto_priority import suggest_priority
        result = suggest_priority(title, description, category)
        if result in VALID_PRIORITIES:
            return result
        return "medium"
    except ImportError:
        return "medium"
    except Exception:
        return "medium"

def _get_user(connection, user_id):
    cursor = connection.execute(
        "SELECT id, username, role, is_active FROM users WHERE id = ?", (user_id,)
    )
    return cursor.fetchone()

def _get_ticket(connection, ticket_id):
    cursor = connection.execute(
        "SELECT * FROM tickets WHERE id = ?", (ticket_id,)
    )
    return cursor.fetchone()

def create_ticket(created_by, title, description, category, priority=None):
    title = (title or "").strip()
    description = (description or "").strip()
    if not title or not description:
        raise ValueError("Baslik ve aciklama bos olamaz.")
    if category not in VALID_CATEGORIES:
        raise ValueError(f"Gecersiz category: {category}. Olmasi gerekenler: {VALID_CATEGORIES}")
    # priority verilmediyse Furkan'in otomatik onceligi calisir
    if priority is None:
        priority = _get_auto_priority(title, description, category)
    if priority not in VALID_PRIORITIES:
        raise ValueError(f"Gecersiz priority: {priority}")

    now = _now()
    connection = get_connection()
    try:
        creator = _get_user(connection, created_by)
        if creator is None or not creator["is_active"]:
            raise ValueError("Ticket olusturan kullanici bulunamadi veya pasif.")
        cursor = connection.execute("""
            INSERT INTO tickets (title, description, category, priority, status, created_by, created_at, updated_at)
            VALUES (?, ?, ?, ?, 'open', ?, ?, ?)
        """, (title, description, category, priority, created_by, now, now))
        ticket_id = cursor.lastrowid
        _insert_log(connection, ticket_id, created_by, "ticket_created", old_value=None, new_value="open", created_at=now)
        connection.commit()
        return ticket_id
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

def get_ticket_by_id(ticket_id):
    connection = get_connection()
    try:
        return _get_ticket(connection, ticket_id)
    finally:
        connection.close()

def get_ticket_for_user(ticket_id, requesting_user_id):
    """Selenur icin: requester sadece kendi ticket'ini gorebilir (Yagmur'un 5. maddesi)."""
    connection = get_connection()
    try:
        user = _get_user(connection, requesting_user_id)
        if user is None:
            raise ValueError("Kullanici bulunamadi.")
        ticket = _get_ticket(connection, ticket_id)
        if ticket is None:
            return None
        if user["role"] == "requester" and ticket["created_by"] != requesting_user_id:
            raise PermissionError("Bu ticket'i goruntuleme yetkin yok.")
        return ticket
    finally:
        connection.close()

def get_tickets_by_user(user_id):
    connection = get_connection()
    try:
        cursor = connection.execute("""
            SELECT * FROM tickets WHERE created_by = ? ORDER BY created_at DESC
        """, (user_id,))
        return cursor.fetchall()
    finally:
        connection.close()

def get_visible_tickets(requesting_user_id):
    """Selenur'un dashboard'da kullanacagi fonksiyon: requester -> sadece kendin, agent/admin -> hepsi."""
    connection = get_connection()
    try:
        user = _get_user(connection, requesting_user_id)
        if user is None:
            raise ValueError("Kullanici bulunamadi.")
        if user["role"] == "requester":
            cursor = connection.execute("SELECT * FROM tickets WHERE created_by = ? ORDER BY created_at DESC", (requesting_user_id,))
            return cursor.fetchall()
        cursor = connection.execute("SELECT * FROM tickets ORDER BY created_at DESC")
        return cursor.fetchall()
    finally:
        connection.close()

def get_all_tickets(status=None, priority=None, category=None, search=None, created_by=None, assigned_to=None):
    connection = get_connection()
    try:
        query = "SELECT * FROM tickets WHERE 1=1"
        params = []
        if status:
            if status not in VALID_STATUSES:
                raise ValueError(f"Gecersiz status: {status}")
            query += " AND status = ?"
            params.append(status)
        if priority:
            query += " AND priority = ?"
            params.append(priority)
        if category:
            query += " AND category = ?"
            params.append(category)
        if created_by is not None:
            query += " AND created_by = ?"
            params.append(created_by)
        if assigned_to is not None:
            query += " AND assigned_to = ?"
            params.append(assigned_to)
        if search:
            query += " AND (title LIKE ? OR description LIKE ?)"
            params.extend([f"%{search}%", f"%{search}%"])
        query += " ORDER BY created_at DESC"
        cursor = connection.execute(query, params)
        return cursor.fetchall()
    finally:
        connection.close()

def update_ticket_status(ticket_id, user_id, new_status):
    if new_status not in VALID_STATUSES:
        raise ValueError(f"Gecersiz status: {new_status}")
    now = _now()
    connection = get_connection()
    try:
        ticket = _get_ticket(connection, ticket_id)
        if ticket is None:
            return False
        actor = _get_user(connection, user_id)
        if actor is None or not actor["is_active"]:
            raise ValueError("Islemi yapan kullanici bulunamadi veya pasif.")
        if actor["role"] == "requester" and ticket["created_by"] != user_id:
            raise PermissionError("Bu ticket'in statusunu degistirme yetkin yok.")
        old_status = ticket["status"]
        if old_status == new_status:
            return True
        # Gecis kurali kontrolu
        if new_status not in ALLOWED_TRANSITIONS.get(old_status, set()):
            raise ValueError(f"Gecersiz durum gecisi: {old_status} -> {new_status}. Izinli gecisler: {ALLOWED_TRANSITIONS}")
        if new_status == "closed":
            closed_at = now
        elif old_status == "closed":
            closed_at = None  # yeniden acildi
        else:
            closed_at = ticket["closed_at"]
        connection.execute("""
            UPDATE tickets SET status = ?, updated_at = ?, closed_at = ? WHERE id = ?
        """, (new_status, now, closed_at, ticket_id))
        _insert_log(connection, ticket_id, user_id, "status_changed", old_value=old_status, new_value=new_status, created_at=now)
        connection.commit()
        return True
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

def update_ticket_priority(ticket_id, user_id, new_priority):
    # Yagmur'un 1. maddesi: sadece agent/admin degistirebilir, requester degistiremez (kendi ticket'i bile olsa)
    if new_priority not in VALID_PRIORITIES:
        raise ValueError(f"Gecersiz priority: {new_priority}")
    now = _now()
    connection = get_connection()
    try:
        ticket = _get_ticket(connection, ticket_id)
        if ticket is None:
            return False
        actor = _get_user(connection, user_id)
        if actor is None or not actor["is_active"]:
            raise ValueError("Islemi yapan kullanici bulunamadi veya pasif.")
        if actor["role"] not in ("agent", "admin"):
            raise PermissionError("Oncelik degistirme yetkisi sadece agent/admin'de.")
        old_priority = ticket["priority"]
        if old_priority == new_priority:
            return True
        connection.execute("UPDATE tickets SET priority = ?, updated_at = ? WHERE id = ?", (new_priority, now, ticket_id))
        _insert_log(connection, ticket_id, user_id, "priority_changed", old_value=old_priority, new_value=new_priority, created_at=now)
        connection.commit()
        return True
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

def assign_ticket(ticket_id, user_id, assigned_to):
    now = _now()
    connection = get_connection()
    try:
        ticket = _get_ticket(connection, ticket_id)
        if ticket is None:
            return False
        actor = _get_user(connection, user_id)
        if actor is None or not actor["is_active"]:
            raise ValueError("Islemi yapan kullanici bulunamadi veya pasif.")
        if actor["role"] not in ("agent", "admin"):
            raise PermissionError("Ticket atama yetkisi sadece agent/admin'de.")
        target = _get_user(connection, assigned_to)
        if target is None:
            raise ValueError("Atanacak kullanici bulunamadi.")
        if target["role"] != "agent" or not target["is_active"]:
            raise ValueError("Atanan kisi aktif bir agent olmali.")
        old_assigned = ticket["assigned_to"]
        if old_assigned == assigned_to:
            return True
        connection.execute("UPDATE tickets SET assigned_to = ?, updated_at = ? WHERE id = ?", (assigned_to, now, ticket_id))
        _insert_log(connection, ticket_id, user_id, "ticket_assigned",
                    old_value=str(old_assigned) if old_assigned is not None else None,
                    new_value=str(assigned_to), created_at=now)
        connection.commit()
        return True
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()