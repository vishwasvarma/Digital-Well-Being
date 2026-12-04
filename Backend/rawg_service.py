"""Minimal RAWG client used only as a secondary title lookup.

RAWG does not provide authoritative executable identification, so results are
treated as supporting evidence with modest confidence.
"""

import requests

from .config import get_rawg_api_key, has_rawg_api_key

RAWG_GAMES_URL = "https://api.rawg.io/api/games"


class RAWGError(Exception):
    pass


def lookup_title(title, timeout=15):
    """Search RAWG for a title; returns a dict or None. Missing key skips."""
    if not title or not has_rawg_api_key():
        return None

    try:
        response = requests.get(
            RAWG_GAMES_URL,
            params={"key": get_rawg_api_key(), "search": title, "page_size": 5},
            timeout=timeout,
        )
    except requests.RequestException as exc:
        raise RAWGError(f"RAWG request failed: {exc}") from exc

    if response.status_code != 200:
        raise RAWGError(f"RAWG request failed with status {response.status_code}")

    try:
        data = response.json()
    except ValueError as exc:
        raise RAWGError("RAWG response was not valid JSON") from exc

    results = data.get("results") or []
    if not results:
        return None

    best = results[0]
    if not best.get("name"):
        return None

    return {
        "game_name": best.get("name"),
        "external_game_id": str(best.get("id")) if best.get("id") else None,
        "confidence": 0.55,
        "source": "RAWG",
    }
