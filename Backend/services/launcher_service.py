"""Service facade for launcher and installed-game detection helpers."""

from ..launcher_detector import (
    is_helper_executable,
    is_launcher_process,
    launcher_evidence,
    path_suggests_game,
    steam_evidence,
)


def is_launcher(executable_name):
    return is_launcher_process(executable_name)


def is_helper(executable_name):
    return is_helper_executable(executable_name)


def get_evidence(executable_name, executable_path=None):
    return launcher_evidence(executable_name, executable_path)


def suggests_game(executable_path):
    return path_suggests_game(executable_path)


def steam_game(executable_name):
    return steam_evidence(executable_name)