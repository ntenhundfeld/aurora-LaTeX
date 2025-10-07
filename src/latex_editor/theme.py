from __future__ import annotations

from dataclasses import dataclass
from typing import Dict

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication


@dataclass(frozen=True)
class ThemeDefinition:
    palette: Dict[int, Dict[int, QColor]]
    stylesheet: str


_DARK_PALETTE = {
    QPalette.Window: QColor(30, 30, 36),
    QPalette.WindowText: QColor(235, 235, 235),
    QPalette.Base: QColor(24, 24, 32),
    QPalette.AlternateBase: QColor(38, 38, 48),
    QPalette.ToolTipBase: QColor(48, 48, 60),
    QPalette.ToolTipText: QColor(235, 235, 235),
    QPalette.Text: QColor(235, 235, 235),
    QPalette.Button: QColor(38, 38, 48),
    QPalette.ButtonText: QColor(235, 235, 235),
    QPalette.BrightText: QColor(255, 102, 102),
    QPalette.Highlight: QColor(98, 160, 234),
    QPalette.HighlightedText: QColor(15, 15, 20),
    QPalette.Mid: QColor(90, 90, 110),
}

_DARK_STYLESHEET = """
QMainWindow, QWidget { background-color: #1e1e24; color: #f0f0f0; }
QPlainTextEdit, QTextEdit { background-color: #15151b; border: 1px solid #2d2d36; }
QToolBar { spacing: 8px; padding: 6px; background-color: #23232b; border-bottom: 1px solid #2d2d36; }
QToolBar QToolButton { color: #f0f0f0; padding: 6px 10px; border-radius: 4px; }
QToolBar QToolButton:hover { background-color: #2e2e3a; }
QMenuBar { background-color: #23232b; color: #f0f0f0; }
QMenu { background-color: #23232b; color: #f0f0f0; }
QStatusBar { background-color: #23232b; color: #bbbbc4; }
QSplitter::handle { background-color: #2d2d37; }
QLineEdit { background-color: #1b1b22; border: 1px solid #2d2d36; padding: 4px 6px; }
QPushButton { background-color: #356fee; color: white; border-radius: 4px; padding: 6px 14px; }
QPushButton:hover { background-color: #4d82f2; }
QPushButton:disabled { background-color: #2a2a33; color: #7d7d86; }
QListWidget { background-color: #1b1b22; border: 1px solid #2d2d36; }
QProgressBar { border: 1px solid #444; border-radius: 3px; text-align: center; }
QProgressBar::chunk { background-color: #4d82f2; }
"""

_LIGHT_PALETTE = {
    QPalette.Window: QColor(247, 247, 250),
    QPalette.WindowText: QColor(33, 37, 41),
    QPalette.Base: QColor(255, 255, 255),
    QPalette.AlternateBase: QColor(235, 238, 242),
    QPalette.ToolTipBase: QColor(255, 255, 255),
    QPalette.ToolTipText: QColor(33, 37, 41),
    QPalette.Text: QColor(33, 37, 41),
    QPalette.Button: QColor(236, 239, 244),
    QPalette.ButtonText: QColor(33, 37, 41),
    QPalette.BrightText: QColor(200, 0, 0),
    QPalette.Highlight: QColor(65, 120, 225),
    QPalette.HighlightedText: QColor(255, 255, 255),
    QPalette.Mid: QColor(150, 150, 160),
}

_LIGHT_STYLESHEET = """
QMainWindow, QWidget { background-color: #f7f7fa; color: #212529; }
QPlainTextEdit, QTextEdit { background-color: #ffffff; border: 1px solid #d0d4dc; }
QToolBar { spacing: 8px; padding: 6px; background-color: #e9edf5; border-bottom: 1px solid #d0d4dc; }
QToolBar QToolButton { color: #212529; padding: 6px 10px; border-radius: 4px; }
QToolBar QToolButton:hover { background-color: #d6deed; }
QMenuBar { background-color: #e9edf5; color: #212529; }
QMenu { background-color: #ffffff; color: #212529; }
QStatusBar { background-color: #e9edf5; color: #5f6368; }
QSplitter::handle { background-color: #d0d4dc; }
QLineEdit { background-color: #ffffff; border: 1px solid #d0d4dc; padding: 4px 6px; }
QPushButton { background-color: #4a77f3; color: white; border-radius: 4px; padding: 6px 14px; }
QPushButton:hover { background-color: #5f88f5; }
QPushButton:disabled { background-color: #e0e4ed; color: #9aa0a6; }
QListWidget { background-color: #ffffff; border: 1px solid #d0d4dc; }
QProgressBar { border: 1px solid #cbd0d9; border-radius: 3px; text-align: center; }
QProgressBar::chunk { background-color: #4a77f3; }
"""


THEMES: Dict[str, ThemeDefinition] = {
    "dark": ThemeDefinition(palette=_DARK_PALETTE, stylesheet=_DARK_STYLESHEET),
    "light": ThemeDefinition(palette=_LIGHT_PALETTE, stylesheet=_LIGHT_STYLESHEET),
}


def apply_theme(app: QApplication, theme_name: str) -> str:
    """Apply the named theme to the QApplication.

    Returns the actual theme applied (falls back to "dark" if unknown).
    """

    theme_key = theme_name.lower()
    theme = THEMES.get(theme_key) or THEMES["dark"]

    palette = QPalette()
    for role, color in theme.palette.items():
        palette.setColor(QPalette.Active, role, color)
        palette.setColor(QPalette.Inactive, role, color)
        if role != QPalette.HighlightedText:
            palette.setColor(QPalette.Disabled, role, color)

    app.setStyle("Fusion")
    app.setPalette(palette)
    app.setStyleSheet(theme.stylesheet)

    actual = next((name for name, definition in THEMES.items() if definition is theme), "dark")
    return actual


def available_themes() -> list[str]:
    return list(THEMES.keys())
