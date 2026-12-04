"""Configuration loading for backend services.

Credentials are read from Backend/.env and are never hardcoded.
"""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - dependency guard
    load_dotenv = None

BACKEND_DIR = Path(__file__).resolve().parent
ENV_PATH = BACKEND_DIR / ".env"

if load_dotenv is not None and ENV_PATH.exists():
    load_dotenv(dotenv_path=ENV_PATH, override=False)


def get_twitch_credentials():
    """Return (client_id, client_secret) or (None, None) if unconfigured."""
    return (
        os.getenv("TWITCH_CLIENT_ID") or None,
        os.getenv("TWITCH_CLIENT_SECRET") or None,
    )


def has_twitch_credentials():
    client_id, client_secret = get_twitch_credentials()
    return bool(client_id and client_secret)


def get_rawg_api_key():
    return os.getenv("RAWG_API_KEY") or None


def has_rawg_api_key():
    return bool(get_rawg_api_key())


def get_database_path():
    return os.getenv("WELL_BEING_DB") or str(BACKEND_DIR / "well_being.db")


def get_cache_ttl_days():
    try:
        return int(os.getenv("GAME_CACHE_TTL_DAYS", "30"))
    except ValueError:
        return 30
