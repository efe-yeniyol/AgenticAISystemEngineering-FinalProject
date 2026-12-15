"""User lookup helpers (SQLite)."""
import sqlite3


def connect(path: str = ":memory:") -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, email TEXT, name TEXT, role TEXT)")
    return conn


def find_user_by_email(conn: sqlite3.Connection, email: str):
    row = conn.execute("SELECT id, email, name, role FROM users WHERE email = ?", (email,)).fetchone()
    return row
