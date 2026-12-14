"""SQLAlchemy engine, session factory and database bootstrap for the FastAPI backend."""

from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker

from .config import get_database_path

DATABASE_URL = "sqlite+pysqlite:///" + str(get_database_path()).replace("\\", "/")

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

Base = declarative_base()


def get_db():
    """FastAPI dependency that yields a SQLAlchemy session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Columns added after the original Phase 5 physiology table shipped.  SQLite's
# CREATE TABLE IF NOT EXISTS does not alter existing tables, so add any missing
# columns in place to keep older databases usable.
_PHYSIOLOGY_MIGRATIONS = {
    "device": "VARCHAR",
    "data_quality": "VARCHAR NOT NULL DEFAULT 'unknown'",
    "is_clinically_validated": "BOOLEAN NOT NULL DEFAULT 0",
    "original_metric_name": "VARCHAR",
}


def _apply_sqlite_migrations(conn):
    rows = conn.execute(text("PRAGMA table_info(physiological_records)")).fetchall()
    existing = {row[1] for row in rows}
    if not existing:
        return
    for column, ddl in _PHYSIOLOGY_MIGRATIONS.items():
        if column not in existing:
            conn.execute(
                text(f"ALTER TABLE physiological_records ADD COLUMN {column} {ddl}")
            )


def init_db():
    """Create the SQLite schema when missing and return the database path."""
    from . import models  # noqa: F401  # registers models on Base.metadata
    from .game_cache import SCHEMA as _CACHE_SCHEMA
    from .session_store import SCHEMA as _SESSIONS_SCHEMA

    with engine.begin() as conn:
        for script in (_SESSIONS_SCHEMA, _CACHE_SCHEMA):
            statements = [s.strip() for s in script.split(";") if s and s.strip()]
            for statement in statements:
                conn.execute(text(statement))

    Base.metadata.create_all(bind=engine, checkfirst=True)

    with engine.begin() as conn:
        _apply_sqlite_migrations(conn)

    return get_database_path()