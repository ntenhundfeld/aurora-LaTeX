from __future__ import annotations

from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import QApplication

from .settings import APP_NAME, APP_ORG
from .theme import apply_theme


class LatexEditorApplication(QApplication):
    """Application wrapper configuring high-DPI behavior and palette."""

    def __init__(self, argv: list[str]) -> None:
        super().__init__(argv)
        QCoreApplication.setApplicationName(APP_NAME)
        QCoreApplication.setOrganizationName(APP_ORG)
        apply_theme(self, "dark")
