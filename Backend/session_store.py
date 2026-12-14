"""SQLite persistence for gaming sessions (Phase 4)."""

import json
import os
import sqlite3
from datetime import datetime, timezone

from .config import get_database_path

SCHEMA = """
CREATE TABLE IF NOT EXISTS gaming_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_key TEXT NOT NULL,
    game_name TEXT,
    primary_process_id INTEGER,
    process_ids TEXT,
    start_time TEXT NOT NULL,
    end_time TEXT,
    duration_seconds REAL DEFAULT 0,
    session_status TEXT NOT NULL,
    detection_source TEXT,
    confidence REAL,
    resource_summary TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_gaming_sessions_status
    ON gaming_sessions (session_status);
CREATE INDEX IF NOT EXISTS idx_gaming_sessions_key
    ON gaming_sessions (session_key);
"""


def _now_utc():
    return datetime.now(timezone.utc)


def _now_iso():
    return _now_utc().isoformat()


def init_db(db_path=None):
    path = db_path or get_database_path()
    directory = os.path.dirname(os.path.abspath(path))
    if directory:
        os.makedirs(directory, exist_ok=True)
    conn = sqlite3.connect(path)
    try:
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()
    return path


def _connect(db_path=None):
    path = init_db(db_path)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def create_session(record, db_path=None):
    conn = _connect(db_path)
    now = _now_iso()
    try:
        cur = conn.execute(
            """
            INSERT INTO gaming_sessions (
                session_key, game_name, primary_process_id, process_ids,
                start_time, end_time, duration_seconds, session_status,
                detection_source, confidence, resource_summary, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record["session_key"],
                record.get("game_name"),
                record.get("primary_process_id"),
                json.dumps(sorted(set(record.get("process_ids") or []))),
                record["start_time"],
                record.get("end_time"),
                float(record.get("duration_seconds") or 0.0),
                record.get("session_status", "active"),
                record.get("detection_source"),
                record.get("confidence"),
                json.dumps(record.get("resource_summary") or {}),
                now,
                now,
            ),
        )
        conn.commit()
        return int(cur.lastrowid)
    finally:
        conn.close()


def update_session(session_id, updates, db_path=None):
    if not session_id:
        return False
    allowed = {
        "game_name", "primary_process_id", "process_ids", "start_time",
        "end_time", "duration_seconds", "session_status", "detection_source",
        "confidence", "resource_summary",
    }
    sets = []
    values = []
    for key, value in updates.items():
        if key not in allowed:
            continue
        if key in ("process_ids", "resource_summary"):
            value = json.dumps(value)
        sets.append(f"{key} = ?")
        values.append(value)
    if not sets:
        return False
    sets.append("updated_at = ?")
    values.append(_now_iso())
    values.append(int(session_id))
    conn = _connect(db_path)
    try:
        conn.execute(
            f"UPDATE gaming_sessions SET {', '.join(sets)} WHERE id = ?",
            values,
        )
        conn.commit()
        return True
    finally:
        conn.close()


def close_open_sessions(end_time=None, status="interrupted", db_path=None):
    """Close any sessions left active (e.g. after crash/restart)."""
    conn = _connect(db_path)
    end = end_time or _now_iso()
    try:
        rows = conn.execute(
            "SELECT id, start_time FROM gaming_sessions WHERE session_status = 'active'"
        ).fetchall()
        for row in rows:
            try:
                start = datetime.fromisoformat(row["start_time"])
                end_dt = datetime.fromisoformat(end)
                if start.tzinfo is None:
                    start = start.replace(tzinfo=timezone.utc)
                if end_dt.tzinfo is None:
                    end_dt = end_dt.replace(tzinfo=timezone.utc)
                duration = max(0.0, (end_dt - start).total_seconds())
            except Exception:
                duration = 0.0
            conn.execute(
                """
                UPDATE gaming_sessions
                SET end_time = ?, duration_seconds = ?, session_status = ?, updated_at = ?
                WHERE id = ?
                """,
                (end, duration, status, _now_iso(), row["id"]),
            )
        conn.commit()
        return len(rows)
    finally:
        conn.close()


def get_session(session_id, db_path=None):
    """Return a single session by its database id, or None when missing."""
    conn = _connect(db_path)
    try:
        row = conn.execute(
            "SELECT * FROM gaming_sessions WHERE id = ?",
            (int(session_id),),
        ).fetchone()
        if row is None:
            return None
        item = dict(row)
        for key in ("process_ids", "resource_summary"):
            if item.get(key):
                try:
                    item[key] = json.loads(item[key])
                except Exception:
                    pass
        return item
    finally:
        conn.close()


def list_sessions(limit=50, status=None, db_path=None):
    conn = _connect(db_path)
    try:
        if status:
            rows = conn.execute(
                """
                SELECT * FROM gaming_sessions WHERE session_status = ?
                ORDER BY start_time DESC LIMIT ?
                """,
                (status, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM gaming_sessions ORDER BY start_time DESC LIMIT ?",
                (limit,),
            ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            for key in ("process_ids", "resource_summary"):
                if item.get(key):
                    try:
                        item[key] = json.loads(item[key])
                    except Exception:
                        pass
            result.append(item)
        return result
    finally:
        conn.close()
