import sqlite3
from datetime import datetime, timezone
from database import get_connection
from werkzeug.security import generate_password_hash


def create_user(username, password, role):
    username = username.strip()

    if not username:
        raise ValueError("Username cannot be empty.")

    if not password or len(password) < 8:
        raise ValueError("Password must be at least 8 characters.")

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
    username = username.strip()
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