import sqlite3
import os
from datetime import datetime, timezone

DB_PATH = os.environ.get("DB_PATH", "/app/data/greenhouse.db")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
    finally:
        conn.close()


def _normalize_utc_iso(raw: str) -> str:
    """Convert various ISO formats to UTC with Z suffix."""
    if raw.endswith("Z"):
        return raw
    if raw.endswith("+00:00"):
        return raw[:-6] + "Z"
    try:
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        else:
            dt = dt.astimezone(timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return raw


def _migrate_shift_timestamps(conn: sqlite3.Connection):
    """Migrate existing shift timestamps to UTC Z format."""
    rows = conn.execute("SELECT id, start_iso, end_iso FROM shift_roster").fetchall()
    for row in rows:
        new_start = _normalize_utc_iso(row["start_iso"])
        new_end = _normalize_utc_iso(row["end_iso"])
        if new_start != row["start_iso"] or new_end != row["end_iso"]:
            conn.execute(
                "UPDATE shift_roster SET start_iso = ?, end_iso = ? WHERE id = ?",
                (new_start, new_end, row["id"]),
            )


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript(SCHEMA)
    _migrate_shift_timestamps(conn)
    conn.commit()
    conn.close()


SCHEMA = """\
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('operator','supervisor','admin'))
);

CREATE TABLE IF NOT EXISTS zones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL
);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    zone_id INTEGER NOT NULL REFERENCES zones(id),
    metric TEXT NOT NULL CHECK(metric IN ('temp','rh','co2')),
    value REAL NOT NULL,
    threshold REAL NOT NULL,
    status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','acked','closed')),
    acked_by INTEGER REFERENCES users(id),
    acked_at TEXT,
    closed_by INTEGER REFERENCES users(id),
    closed_at TEXT,
    resolution TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS shift_roster (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    operator_id INTEGER NOT NULL REFERENCES users(id),
    start_iso TEXT NOT NULL,
    end_iso TEXT NOT NULL
);
"""
