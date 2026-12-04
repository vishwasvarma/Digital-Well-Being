"""SQLite cache for hybrid game classification results.

A cache hit avoids repeated online lookups. Online services are only queried
when no valid cache entry exists.
"""

import os
import sqlite3
from datetime import datetime, timedelta, timezone

from .config import get_cache_ttl_days, get_database_path


SCHEMA = """
CREATE TABLE IF NOT EXISTS game_identification_cache (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    executable_name TEXT NOT NULL,
    executable_path TEXT,
    process_name TEXT,
    game_name TEXT,
    classification TEXT NOT NULL,
    detection_source TEXT,
    confidence REAL,
    external_game_id TEXT,
    last_verified_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_game_cache_exec
    ON game_identification_cache (executable_name);
"""

VALID_CLASSIFICATIONS = {"Game", "Non-game", "Unknown"}


def _normalise_name(value):
    if not value:
        return None
    return value.strip().lower()


def _now_utc():
    return datetime.now(timezone.utc)


def init_cache(db_path=None):
    path = db_path or get_database_path()
    directory = os.path.dirname(os.path.abspath(path))
    if directory:
        os.makedirs(directory, exist_ok=True)
    connection = sqlite3.connect(path)
    try:
        connection.executescript(SCHEMA)
        connection.commit()
    finally:
        connection.close()
    return path


def _row_to_record(row):
    return {
        "executable_name": row[0],
        "executable_path": row[1],
        "process_name": row[2],
        "game_name": row[3],
        "classification": row[4],
        "detection_source": row[5],
        "confidence": row[6],
        "external_game_id": row[7],
        "last_verified_at": row[8],
    }


def get_cached_classification(executable_name, db_path=None, ttl_days=None):
    """Return a valid cached record for executable_name, or None."""
    key = _normalise_name(executable_name)
    if not key:
        return None

    path = init_cache(db_path)
    ttl = get_cache_ttl_days() if ttl_days is None else ttl_days
    cutoff = (_now_utc() - timedelta(days=ttl)).isoformat()

    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    try:
        row = connection.execute(
            """
            SELECT executable_name, executable_path, process_name, game_name,
                   classification, detection_source, confidence,
                   external_game_id, last_verified_at
            FROM game_identification_cache
            WHERE LOWER(executable_name) = ?
              AND last_verified_at >= ?
            """,
            (key, cutoff),
        ).fetchone()
    finally:
        connection.close()

    return _row_to_record(tuple(row)) if row else None


def save_classification(record, db_path=None):
    """Insert or replace a classification result (ignores Unknown results)."""
    classification = record.get("classification")
    if classification not in VALID_CLASSIFICATIONS:
        return False
    if classification == "Unknown":
        return False

    executable_name = (record.get("executable_name") or "").strip()
    if not executable_name:
        return False

    path = init_cache(db_path)
    now = _now_utc().isoformat()

    connection = sqlite3.connect(path)
    try:
        connection.execute(
            """
            INSERT INTO game_identification_cache (
                executable_name, executable_path, process_name, game_name,
                classification, detection_source, confidence,
                external_game_id, last_verified_at, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(executable_name) DO UPDATE SET
                executable_path = excluded.executable_path,
                process_name = excluded.process_name,
                game_name = excluded.game_name,
                classification = excluded.classification,
                detection_source = excluded.detection_source,
                confidence = excluded.confidence,
                external_game_id = excluded.external_game_id,
                last_verified_at = excluded.last_verified_at
            """,
            (
                executable_name.lower(),
                record.get("executable_path"),
                record.get("process_name"),
                record.get("game_name"),
                classification,
                record.get("detection_source"),
                record.get("confidence"),
                record.get("external_game_id"),
                now,
                now,
            ),
        )
        connection.commit()
    finally:
        connection.close()
    return True


def invalidate_cache(executable_name=None, db_path=None):
    """Delete one cache entry, or the whole cache when no name is given."""
    path = init_cache(db_path)
    connection = sqlite3.connect(path)
    try:
        if executable_name:
            connection.execute(
                "DELETE FROM game_identification_cache WHERE LOWER(executable_name) = ?",
                (executable_name.strip().lower(),),
            )
        else:
            connection.execute("DELETE FROM game_identification_cache")
        connection.commit()
    finally:
        connection.close()


def list_cache(db_path=None):
    path = init_cache(db_path)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            """
            SELECT executable_name, executable_path, process_name, game_name,
                   classification, detection_source, confidence,
                   external_game_id, last_verified_at
            FROM game_identification_cache
            ORDER BY last_verified_at DESC
            """
        ).fetchall()
    finally:
        connection.close()
    return [_row_to_record(tuple(row)) for row in rows]
