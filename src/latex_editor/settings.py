from __future__ import annotations

import json
import copy
from pathlib import Path
from typing import Optional, TYPE_CHECKING

from PySide6.QtCore import QSettings


if TYPE_CHECKING:  # pragma: no cover
    from .compiler import CompilerCandidate

APP_ORG = "LocalTools"
APP_NAME = "AuroraLaTeX"  # friendly app name


DEFAULT_SYNTAX_COLORS = {
    "command": "#82aaff",
    "math": "#c3e88d",
    "option": "#89ddff",
    "comment": "#5c6370",
    "section": "#f78c6c",
}



class AppSettings:
    """Typed wrapper around QSettings for application preferences."""

    def __init__(self) -> None:
        self._settings = QSettings(APP_ORG, APP_NAME)

    def last_directory(self) -> Path:
        value = self._settings.value("paths/last_directory", str(Path.home()), type=str)
        return Path(value)

    def set_last_directory(self, path: Path) -> None:
        self._settings.setValue("paths/last_directory", str(path))

    def preferred_compiler(self) -> Optional[dict[str, object]]:
        raw = self._settings.value("compiler/candidate", "", type=str)
        if not raw:
            return None
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return None
        if not {"executable", "arguments", "label"}.issubset(data):
            return None
        return data

    def set_preferred_compiler(self, candidate: "CompilerCandidate") -> None:
        payload = {
            "executable": candidate.executable,
            "arguments": candidate.arguments,
            "label": candidate.label,
        }
        self._settings.setValue("compiler/candidate", json.dumps(payload))

    def theme(self) -> str:
        return self._settings.value("ui/theme", "dark", type=str)

    def set_theme(self, theme: str) -> None:
        self._settings.setValue("ui/theme", theme)

    def syntax_colors(self) -> dict[str, str]:
        raw = self._settings.value("editor/syntax_colors", "", type=str)
        if not raw:
            return copy.deepcopy(DEFAULT_SYNTAX_COLORS)
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return copy.deepcopy(DEFAULT_SYNTAX_COLORS)
        colors: dict[str, str] = {}
        for key, default in DEFAULT_SYNTAX_COLORS.items():
            value = data.get(key, default)
            if isinstance(value, str) and value.startswith("#") and len(value) in {4, 7}:
                colors[key] = value
            else:
                colors[key] = default
        return colors

    def set_syntax_colors(self, colors: dict[str, str]) -> None:
        payload = {
            key: colors.get(key, default)
            for key, default in DEFAULT_SYNTAX_COLORS.items()
        }
        self._settings.setValue("editor/syntax_colors", json.dumps(payload))

    def wrap_lines(self) -> bool:
        return self._settings.value("editor/wrap_text", True, type=bool)

    def set_wrap_lines(self, enabled: bool) -> None:
        self._settings.setValue("editor/wrap_text", bool(enabled))
