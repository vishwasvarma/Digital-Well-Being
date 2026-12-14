"""Launcher detection helpers for hybrid game identification.

This module inspects on-disk launcher metadata (e.g. Steam library manifests)
and process paths. It does not assume that every process launched by a
launcher is a game.
"""

import os
import re
from pathlib import Path

LAUNCHER_PROCESS_NAMES = {
    "steam.exe",
    "steamwebhelper.exe",
    "epicgameslauncher.exe",
    "galaxyclient.exe",
    "galaxyclient helper.exe",
    "upc.exe",
    "ubisoftconnect.exe",
    "ubisoftgamelauncher.exe",
    "battle.net.exe",
    "agent.exe",
    "origin.exe",
    "eadesktop.exe",
}

GAME_PATH_MARKERS = (
    "\\steamapps\\common\\",
    "\\epic games\\",
    "\\gog galaxy\\games\\",
    "\\ubisoft game launcher\\games\\",
    "\\ubisoft\\ubisoft game launcher\\games\\",
    "\\battle.net\\",
)

# Files that commonly live next to a game but are not games themselves.
NON_GAME_EXECUTABLES = {
    "crashreportclient.exe",
    "crashreportclienteditor.exe",
    "unins000.exe",
    "unins001.exe",
    "unitycrashhandler32.exe",
    "unitycrashhandler64.exe",
    "easyanticheat.exe",
    "easyanticheat_eos.exe",
    "eac_launcher.exe",
    "be_service.exe",
    "battleye.exe",
    "dxsetup.exe",
    "vcredist_x64.exe",
    "vcredist_x86.exe",
    "ue4prereqsetup_x64.exe",
    "ue5prereqsetup_x64.exe",
    "steamerrorreporter.exe",
}


def is_launcher_process(executable_name):
    if not executable_name:
        return False
    return executable_name.strip().lower() in LAUNCHER_PROCESS_NAMES


def is_helper_executable(executable_name):
    if not executable_name:
        return False
    return executable_name.strip().lower() in NON_GAME_EXECUTABLES


def path_suggests_game(executable_path):
    """Return True when the path is inside a known game install location."""
    if not executable_path:
        return False
    lowered = executable_path.replace("/", "\\").lower()
    return any(marker in lowered for marker in GAME_PATH_MARKERS)


def _steam_library_folders():
    """Find Steam library roots using libraryfolders.vdf when available."""
    roots = []
    for base in (
        os.getenv("ProgramFiles(x86)"),
        os.getenv("ProgramFiles"),
    ):
        if base:
            candidate = Path(base) / "Steam"
            if candidate.exists():
                roots.append(candidate)

    vdf = None
    for root in roots:
        candidate = root / "steamapps" / "libraryfolders.vdf"
        if candidate.exists():
            vdf = candidate
            break

    library_roots = list(roots)
    if vdf:
        try:
            text = vdf.read_text(errors="ignore")
            for match in re.finditer(r'"path"\s+"([^"]+)"', text):
                library_roots.append(Path(match.group(1)))
        except OSError:
            pass

    unique = []
    seen = set()
    for root in library_roots:
        key = str(root).lower()
        if key not in seen:
            seen.add(key)
            unique.append(root)
    return unique


def _steam_games_index():
    """Map lowercase executable name -> installed game name from app manifests."""
    index = {}
    for root in _steam_library_folders():
        steamapps = root / "steamapps"
        if not steamapps.exists():
            continue
        for manifest in steamapps.glob("appmanifest_*.acf"):
            try:
                text = manifest.read_text(errors="ignore")
            except OSError:
                continue

            name_match = re.search(r'"name"\s+"([^"]+)"', text)
            if not name_match:
                continue
            game_name = name_match.group(1)

            install_match = re.search(r'"installdir"\s+"([^"]+)"', text)
            if install_match:
                install_dir = steamapps / "common" / install_match.group(1)
                if install_dir.exists():
                    try:
                        for exe in install_dir.rglob("*.exe"):
                            if exe.name.lower() in NON_GAME_EXECUTABLES:
                                continue
                            index[exe.name.lower()] = game_name
                    except OSError:
                        continue
    return index


def steam_evidence(executable_name):
    """Return a game match dict if the executable belongs to a Steam install."""
    if not executable_name:
        return None
    index = _steam_games_index()
    game_name = index.get(executable_name.strip().lower())
    if not game_name:
        return None
    return {
        "game_name": game_name,
        "detection_source": "Steam",
        "confidence": 0.9,
    }


def launcher_evidence(executable_name, executable_path):
    """Return launcher-based game evidence, if any."""
    if is_helper_executable(executable_name):
        return None

    steam = steam_evidence(executable_name)
    if steam:
        return steam

    return None
