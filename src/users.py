import sqlite3
from datetime import datetime, timezone
from database import get_connection
from werkzeug.security import generate_password_hash, check_password_hash

def _clean_username(username):
    """Remove surrounding spaces. A missing or non-text username becomes ""."""
    if not isinstance(username, str):
        return ""
    return username.strip()


def create_user(username, password, role):
    username = _clean_username(username)

    if not username:
        raise ValueError("Username cannot be empty.")

    if not password or len(password) < 8:
        raise ValueError("Password must be at least 8 characters.")

    # The password itself is never stripped; it only may not be all spaces/tabs.
    if not password.strip():
        raise ValueError("Password cannot contain only spaces.")

    if role not in ("requester", "agent", "admin"):
        raise ValueError("Invalid user role.")

    password_hash = generate_password_hash(password)
    created_at = datetime.now(timezone.utc).isoformat()

    connection = get_connection()

    try:
        cursor = connection.execute("""
            INSERT INTO users (username, password_hash, role, created_at)
            VALUES (?, ?, ?, ?)
        """, (username, password_hash, role, created_at))

        connection.commit()
        return cursor.lastrowid

    except sqlite3.IntegrityError as error:
        connection.rollback()

        if error.sqlite_errorcode == sqlite3.SQLITE_CONSTRAINT_UNIQUE:
            raise ValueError("Username already exists.") from error

        raise

    finally:
        connection.close()


def get_user_by_id(user_id):
    connection = get_connection()

    try:
        cursor = connection.execute("""
            SELECT id, username, role, is_active, created_at
            FROM users
            WHERE id = ?
        """, (user_id,))

        return cursor.fetchone()

    finally:
        connection.close()

def get_user_by_username(username):
    username = _clean_username(username)
    if not username:
        return None

    connection = get_connection()

    try:
        cursor = connection.execute("""
            SELECT id, username, role, is_active, created_at
            FROM users
            WHERE username = ?
        """, (username,))

        return cursor.fetchone()

    finally:
        connection.close()    

def authenticate_user(username, password):
    username = _clean_username(username)

    if not username or not password:
        return None

    connection = get_connection()

    try:
        cursor = connection.execute("""
            SELECT id, username, password_hash, role,
                   is_active, created_at
            FROM users
            WHERE username = ?
        """, (username,))

        user = cursor.fetchone()

        if user is None:
            return None

        if not user["is_active"]:
            return None

        if not check_password_hash(user["password_hash"], password):
            return None

        return {
            "id": user["id"],
            "username": user["username"],
            "role": user["role"],
            "is_active": user["is_active"],
            "created_at": user["created_at"]
        }

    finally:
        connection.close()     


def deactivate_user(user_id):
    connection = get_connection()

    try:
        cursor = connection.execute("""
            UPDATE users
            SET is_active = 0
            WHERE id = ? AND is_active = 1
        """, (user_id,))

        connection.commit()
        return cursor.rowcount > 0

    finally:
        connection.close()
                