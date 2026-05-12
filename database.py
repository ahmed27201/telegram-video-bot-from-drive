"""
Database layer — SQLite (zero external dependencies)
Stores: user sessions, monitors, download history, stats
"""
import sqlite3
import json
import time
from contextlib import contextmanager
from config import DB_PATH

@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()

def init_db():
    with get_conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            uid        INTEGER PRIMARY KEY,
            username   TEXT,
            lang       TEXT DEFAULT 'ar',
            joined_at  REAL DEFAULT (unixepoch())
        );

        CREATE TABLE IF NOT EXISTS sessions (
            uid        INTEGER PRIMARY KEY,
            data       TEXT
        );

        CREATE TABLE IF NOT EXISTS monitors (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            uid        INTEGER,
            channel_url TEXT,
            channel_name TEXT,
            last_vid   TEXT,
            quality    TEXT DEFAULT '720',
            created_at REAL DEFAULT (unixepoch())
        );

        CREATE TABLE IF NOT EXISTS history (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            uid        INTEGER,
            url        TEXT,
            title      TEXT,
            platform   TEXT,
            quality    TEXT,
            size_mb    REAL,
            ts         REAL DEFAULT (unixepoch())
        );

        CREATE TABLE IF NOT EXISTS stats (
            uid        INTEGER PRIMARY KEY,
            total_dl   INTEGER DEFAULT 0,
            total_mb   REAL DEFAULT 0
        );
        """)

# ── Sessions ──────────────────────────────────────────
def save_session(uid: int, data: dict):
    with get_conn() as c:
        c.execute("INSERT OR REPLACE INTO sessions VALUES (?,?)",
                  (uid, json.dumps(data, ensure_ascii=False)))

def get_session(uid: int) -> dict:
    with get_conn() as c:
        row = c.execute("SELECT data FROM sessions WHERE uid=?", (uid,)).fetchone()
    return json.loads(row["data"]) if row else {}

def clear_session(uid: int):
    with get_conn() as c:
        c.execute("DELETE FROM sessions WHERE uid=?", (uid,))

# ── Users ─────────────────────────────────────────────
def upsert_user(uid: int, username: str = ""):
    with get_conn() as c:
        c.execute("""INSERT OR IGNORE INTO users(uid,username) VALUES(?,?)""",
                  (uid, username))
        c.execute("INSERT OR IGNORE INTO stats(uid) VALUES(?)", (uid,))

# ── Monitors ──────────────────────────────────────────
def add_monitor(uid: int, url: str, name: str, last_vid: str, quality: str) -> int:
    with get_conn() as c:
        cur = c.execute(
            "INSERT INTO monitors(uid,channel_url,channel_name,last_vid,quality) VALUES(?,?,?,?,?)",
            (uid, url, name, last_vid, quality))
        return cur.lastrowid

def get_monitors(uid: int) -> list:
    with get_conn() as c:
        return c.execute("SELECT * FROM monitors WHERE uid=?", (uid,)).fetchall()

def get_all_monitors() -> list:
    with get_conn() as c:
        return c.execute("SELECT * FROM monitors").fetchall()

def update_monitor_last(monitor_id: int, last_vid: str):
    with get_conn() as c:
        c.execute("UPDATE monitors SET last_vid=? WHERE id=?", (last_vid, monitor_id))

def delete_monitor(monitor_id: int, uid: int):
    with get_conn() as c:
        c.execute("DELETE FROM monitors WHERE id=? AND uid=?", (monitor_id, uid))

def count_monitors(uid: int) -> int:
    with get_conn() as c:
        row = c.execute("SELECT COUNT(*) as n FROM monitors WHERE uid=?", (uid,)).fetchone()
        return row["n"]

# ── History & Stats ───────────────────────────────────
def log_download(uid: int, url: str, title: str, platform: str,
                 quality: str, size_mb: float):
    with get_conn() as c:
        c.execute(
            "INSERT INTO history(uid,url,title,platform,quality,size_mb) VALUES(?,?,?,?,?,?)",
            (uid, url, title, platform, quality, size_mb))
        c.execute("""UPDATE stats SET total_dl=total_dl+1, total_mb=total_mb+?
                     WHERE uid=?""", (size_mb, uid))

def get_history(uid: int, limit: int = 10) -> list:
    with get_conn() as c:
        return c.execute(
            "SELECT * FROM history WHERE uid=? ORDER BY ts DESC LIMIT ?",
            (uid, limit)).fetchall()

def get_stats(uid: int) -> dict:
    with get_conn() as c:
        row = c.execute("SELECT * FROM stats WHERE uid=?", (uid,)).fetchone()
        return dict(row) if row else {"total_dl": 0, "total_mb": 0}
