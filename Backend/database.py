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
    return get_database_path()