"""IGDB service: Twitch application authentication and game lookup.

Authentication uses the Twitch client-credentials flow. Access tokens are
cached in memory and refreshed automatically on expiry. No credentials are
hardcoded; they are read from Backend/.env via config.py.
"""

import time

import requests

from .config import get_twitch_credentials, has_twitch_credentials

TOKEN_URL = "https://id.twitch.tv/oauth2/token"
IGDB_GAMES_URL = "https://api.igdb.com/v4/games"
IGDB_EXECUTABLES_URL = "https://api.igdb.com/v4/executables"


class IGDBError(Exception):
    """Base error for IGDB operations."""


class IGDBConfigurationError(IGDBError):
    """Raised when Twitch credentials are missing."""


class IGDBAuthenticationError(IGDBError):
    """Raised when the Twitch token request fails."""


class IGDBService:
    def __init__(self, timeout=15):
        self.timeout = timeout
        self._access_token = None
        self._expires_at = 0.0

    def _credentials(self):
        client_id, client_secret = get_twitch_credentials()
        if not client_id or not client_secret:
            raise IGDBConfigurationError(
                "Missing TWITCH_CLIENT_ID or TWITCH_CLIENT_SECRET in Backend/.env"
            )
        return client_id, client_secret

    def _token_is_valid(self):
        return bool(self._access_token) and time.time() < (self._expires_at - 60)

    def authenticate(self, force=False):
        """Request an application access token; returns it."""
        if self._token_is_valid() and not force:
            return self._access_token

        client_id, client_secret = self._credentials()
        payload = {
            "client_id": client_id,
            "client_secret": client_secret,
            "grant_type": "client_credentials",
        }
        try:
            response = requests.post(TOKEN_URL, data=payload, timeout=self.timeout)
        except requests.RequestException as exc:
            raise IGDBAuthenticationError(f"Token request failed: {exc}") from exc

        if response.status_code != 200:
            raise IGDBAuthenticationError(
                f"Token request failed with status {response.status_code}"
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise IGDBAuthenticationError("Token response was not valid JSON") from exc

        token = data.get("access_token")
        if not token:
            raise IGDBAuthenticationError("Token response did not include access_token")

        expires_in = int(data.get("expires_in", 3600))
        self._access_token = token
        self._expires_at = time.time() + expires_in
        return self._access_token

    def _headers(self):
        client_id, _ = self._credentials()
        if not self._token_is_valid():
            self.authenticate()
        return {
            "Client-ID": client_id,
            "Authorization": f"Bearer {self._access_token}",
        }

    def _post(self, url, query):
        try:
            response = requests.post(
                url, headers=self._headers(), data=query, timeout=self.timeout
            )
        except requests.RequestException as exc:
            raise IGDBError(f"IGDB request failed: {exc}") from exc

        if response.status_code == 401:
            # Token may have been revoked; refresh once and retry.
            self.authenticate(force=True)
            try:
                response = requests.post(
                    url, headers=self._headers(), data=query, timeout=self.timeout
                )
            except requests.RequestException as exc:
                raise IGDBError(f"IGDB retry failed: {exc}") from exc

        if response.status_code != 200:
            raise IGDBError(
                f"IGDB request failed with status {response.status_code}: "
                f"{response.text[:200]}"
            )

        try:
            return response.json()
        except ValueError as exc:
            raise IGDBError("IGDB response was not valid JSON") from exc

    def lookup_executable(self, executable_name):
        """Look up an executable in IGDB and return the best matching game.

        Returns a dict with game_name/external_game_id/confidence/source or
        None when no match is found. A missing match is not proof that the
        process is not a game.
        """
        if not executable_name:
            return None

        query = (
            f'fields name,game.name,game.id; '
            f'where name ~ "{executable_name}"; '
            f'limit 10;'
        )
        records = self._post(IGDB_EXECUTABLES_URL, query)
        if not records:
            return None

        for record in records:
            game = record.get("game")
            if isinstance(game, dict) and game.get("name"):
                return {
                    "game_name": game.get("name"),
                    "external_game_id": str(game.get("id")) if game.get("id") else None,
                    "confidence": 0.9,
                    "source": "IGDB",
                    "matched_executable": record.get("name"),
                }
        return None

    def search_game(self, title):
        """Search IGDB games by title, used as a fallback lookup."""
        if not title:
            return None

        safe_title = title.replace('"', "")
        query = (
            f'search "{safe_title}"; '
            f'fields name,id; '
            f'limit 5;'
        )
        records = self._post(IGDB_GAMES_URL, query)
        if not records:
            return None

        best = records[0]
        if not best.get("name"):
            return None

        return {
            "game_name": best.get("name"),
            "external_game_id": str(best.get("id")) if best.get("id") else None,
            "confidence": 0.65,
            "source": "IGDB-title",
        }

    def test_authentication(self):
        """Return a small dict describing the authentication result."""
        if not has_twitch_credentials():
            return {
                "ok": False,
                "reason": "missing_credentials",
                "message": "Set TWITCH_CLIENT_ID and TWITCH_CLIENT_SECRET in Backend/.env",
            }
        try:
            self.authenticate(force=True)
        except IGDBError as exc:
            return {"ok": False, "reason": "auth_failed", "message": str(exc)}
        return {"ok": True, "message": "Authentication succeeded"}


if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser(description="Test IGDB authentication")
    parser.add_argument("--test-auth", action="store_true")
    parser.add_argument("--executable", help="Executable name to look up")
    args = parser.parse_args()

    service = IGDBService()
    if args.executable:
        try:
            print(json.dumps(service.lookup_executable(args.executable), indent=2))
        except IGDBError as exc:
            print(f"Lookup failed: {exc}")
    else:
        print(json.dumps(service.test_authentication(), indent=2))
