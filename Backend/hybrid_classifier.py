"""Hybrid game classification using multiple evidence sources.

Order of evaluation:
  1. SQLite cache (valid entries only)
  2. Launcher / installed-game metadata (Steam, Epic/GOG/Ubisoft paths)
  3. IGDB executable lookup (when credentials are configured)
  4. RAWG title lookup (secondary, optional)
  5. Process evidence heuristics

Unknown results are preserved as Unknown. A missing online match is never
treated as proof that a process is not a game.
"""

import logging
import os

from . import game_cache
from .config import has_rawg_api_key, has_twitch_credentials
from .igdb_service import IGDBError, IGDBService
from .launcher_detector import (
    is_helper_executable,
    is_launcher_process,
    launcher_evidence,
    path_suggests_game,
)
from .rawg_service import RAWGError, lookup_title

logger = logging.getLogger(__name__)

SYSTEM_EXECUTABLES = {
    "system",
    "system idle process",
    "smss.exe",
    "csrss.exe",
    "wininit.exe",
    "winlogon.exe",
    "services.exe",
    "lsass.exe",
    "svchost.exe",
    "fontdrvhost.exe",
    "dwm.exe",
    "sihost.exe",
    "taskhostw.exe",
    "ctfmon.exe",
    "explorer.exe",
    "runtimebroker.exe",
    "searchhost.exe",
    "searchapp.exe",
    "startmenuexperiencehost.exe",
    "shellexperiencehost.exe",
    "textinputhost.exe",
    "applicationframehost.exe",
    "regsvr32.exe",
    "conhost.exe",
    "dllhost.exe",
    "spoolsv.exe",
    "audiodg.exe",
    "msmpeng.exe",
    "securityhealthservice.exe",
    "wmiprvse.exe",
    "taskmgr.exe",
    "cmd.exe",
    "powershell.exe",
    "pwsh.exe",
    "windowsterminal.exe",
    "code.exe",
    "notepad.exe",
    "chrome.exe",
    "msedge.exe",
    "firefox.exe",
    "brave.exe",
    "opera.exe",
    "discord.exe",
    "spotify.exe",
    "slack.exe",
    "teams.exe",
    "zoom.exe",
    "python.exe",
    "pythonw.exe",
    "java.exe",
    "node.exe",
    "docker desktop.exe",
}

SYSTEM_PATH_PREFIXES = (
    os.path.join(os.getenv("SystemRoot") or r"C:\Windows", "").lower(),
)

# Paths that indicate developer/tooling executables; prevents false-positive
# IGDB matches for generic tool names (e.g. pet.exe from VS Code Python ext).
NON_GAME_PATH_MARKERS = (
    "\\.vscode\\extensions\\",
    "\\python-env-tools\\",
    "\\microsoft\\windowsapps\\",
    "\\windows kits\\",
    "\\common files\\",
    "\\program files\\git\\",
    "\\program files\\nodejs\\",
)


def _normalise_process_name(value):
    return (value or "").strip().lower()


def _result(process, classification, game_name=None, source=None, confidence=0.0, reason=None):
    return {
        "process_id": process.get("process_id"),
        "process_name": process.get("process_name"),
        "executable_name": process.get("executable_name"),
        "executable_path": process.get("executable_path"),
        "classification": classification,
        "game_name": game_name,
        "detection_source": source,
        "confidence": round(float(confidence), 2),
        "reason": reason,
    }


def _cache_result(process, cached):
    return _result(
        process,
        cached["classification"],
        game_name=cached.get("game_name"),
        source="cache",
        confidence=cached.get("confidence") or 0.9,
        reason="cached",
    )


def _system_process(process):
    return _normalise_process_name(process.get("executable_name")) in SYSTEM_EXECUTABLES


def _in_system_directory(process):
    path = (process.get("executable_path") or "").lower()
    if not path:
        return False
    for prefix in SYSTEM_PATH_PREFIXES:
        if prefix and path.startswith(prefix):
            return True
    return False


def _in_known_tool_directory(process):
    path = (process.get("executable_path") or "").lower()
    if not path:
        return False
    return any(marker in path for marker in NON_GAME_PATH_MARKERS)


def classify_process(
    process,
    igdb=None,
    use_online=True,
    use_cache=True,
    cache_db_path=None,
    logger_override=None,
):
    """Classify one process record and return a result dict."""
    log = logger_override or logger
    executable_name = process.get("executable_name") or process.get("process_name")
    executable_path = process.get("executable_path")

    if not executable_name:
        return _result(process, "Unknown", reason="no executable name")

    if is_launcher_process(executable_name):
        return _result(
            process,
            "Non-game",
            source="launcher-process",
            confidence=0.85,
            reason="launcher executable, not a game",
        )

    if is_helper_executable(executable_name):
        return _result(
            process,
            "Non-game",
            source="helper-executable",
            confidence=0.8,
            reason="known game helper executable",
        )

    if _system_process(process) or _in_system_directory(process):
        return _result(
            process,
            "Non-game",
            source="system-process",
            confidence=0.8,
            reason="known system or application executable",
        )

    if _in_known_tool_directory(process):
        return _result(
            process,
            "Non-game",
            source="tool-path",
            confidence=0.75,
            reason="known developer/tooling executable path",
        )

    if use_cache:
        cached = game_cache.get_cached_classification(
            executable_name, db_path=cache_db_path
        )
        if cached:
            return _cache_result(process, cached)

    evidence = launcher_evidence(executable_name, executable_path)
    if evidence:
        result = _result(
            process,
            "Game",
            game_name=evidence.get("game_name"),
            source=evidence.get("detection_source"),
            confidence=evidence.get("confidence", 0.6),
            reason="launcher/install metadata",
        )
        if use_cache:
            game_cache.save_classification(result, db_path=cache_db_path)
        return result

    if use_online and igdb is not None:
        try:
            match = igdb.lookup_executable(executable_name)
        except IGDBError as exc:
            log.debug("IGDB lookup failed for %s: %s", executable_name, exc)
            match = None
        if match:
            result = _result(
                process,
                "Game",
                game_name=match.get("game_name"),
                source=match.get("source"),
                confidence=match.get("confidence", 0.9),
                reason="IGDB executable match",
            )
            if use_cache:
                game_cache.save_classification(result, db_path=cache_db_path)
            return result

    if use_online and has_rawg_api_key():
        title_guess = os.path.splitext(executable_name)[0]
        try:
            match = lookup_title(title_guess.replace("_", " ").replace("-", " "))
        except RAWGError as exc:
            log.debug("RAWG lookup failed for %s: %s", executable_name, exc)
            match = None
        if match:
            return _result(
                process,
                "Unknown",
                game_name=match.get("game_name"),
                source=match.get("source"),
                confidence=0.45,
                reason="secondary title match only; not authoritative",
            )

    if path_suggests_game(executable_path):
        return _result(
            process,
            "Unknown",
            source="path-heuristic",
            confidence=0.4,
            reason="path looks game-related but unverified",
        )

    if process.get("active_window_title") and process.get("cpu_usage_percent"):
        return _result(
            process,
            "Unknown",
            source="process-evidence",
            confidence=0.3,
            reason="some activity evidence; insufficient to classify",
        )

    return _result(process, "Unknown", reason="insufficient evidence")


def classify_processes(
    processes,
    use_online=True,
    use_cache=True,
    cache_db_path=None,
):
    """Classify a list of process records. Credentials enable online lookups."""
    igdb = None
    if use_online and has_twitch_credentials():
        try:
            igdb = IGDBService()
            igdb.authenticate()
        except IGDBError as exc:
            logger.warning("IGDB unavailable, continuing offline: %s", exc)
            igdb = None

    return [
        classify_process(
            process,
            igdb=igdb,
            use_online=use_online,
            use_cache=use_cache,
            cache_db_path=cache_db_path,
        )
        for process in processes
    ]


def split_by_classification(results):
    """Group classifier results into Game / Non-game / Unknown lists."""
    grouped = {"Game": [], "Non-game": [], "Unknown": []}
    for result in results:
        grouped.setdefault(result["classification"], []).append(result)
    return grouped
