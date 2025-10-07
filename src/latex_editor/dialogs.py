from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Iterable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from .compiler import CompilerCandidate, candidate_from_executable
from .templates import TEMPLATES


class TemplateDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("New Document from Template")
        self.resize(420, 360)
        layout = QVBoxLayout(self)
        self._list = QListWidget()
        for key, template in TEMPLATES.items():
            item = QListWidgetItem(template.name)
            item.setData(Qt.UserRole, key)
            item.setToolTip(template.description)
            self._list.addItem(item)
        self._list.itemDoubleClicked.connect(self._accept)
        layout.addWidget(QLabel("Choose a starting point:"))
        layout.addWidget(self._list)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        if self._list.count():
            self._list.setCurrentRow(0)
        self._selected_key: str | None = None

    def _accept(self) -> None:
        item = self._list.currentItem()
        if not item:
            QMessageBox.warning(self, "No selection", "Please choose a template to continue.")
            return
        self._selected_key = item.data(Qt.UserRole)
        self.accept()

    def selected_template_key(self) -> str | None:
        return self._selected_key


class CompilerSettingsDialog(QDialog):
    def __init__(self, available: Iterable[CompilerCandidate], current: CompilerCandidate, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Compiler Preferences")
        self.resize(480, 240)
        layout = QVBoxLayout(self)

        self._list = QListWidget()
        self._list.setSelectionMode(QListWidget.SingleSelection)
        seen: set[str] = set()
        for candidate in available:
            key = candidate.executable
            if key in seen:
                continue
            seen.add(key)
            item = QListWidgetItem(candidate.label)
            item.setData(Qt.UserRole, candidate)
            exists = Path(candidate.executable).exists() or shutil.which(candidate.executable) is not None
            status_note = "Available" if exists else "Not found on PATH"
            item.setToolTip(
                f"Command: {candidate.executable} {' '.join(candidate.arguments)}\nStatus: {status_note}"
            )
            if not exists:
                item.setForeground(Qt.gray)
            self._list.addItem(item)
            if candidate.executable == current.executable:
                self._list.setCurrentItem(item)
        layout.addWidget(QLabel("Choose the LaTeX compiler to use:"))
        layout.addWidget(self._list)

        extra_layout = QFormLayout()
        self._custom_path = QLineEdit()
        extra_layout.addRow("Custom compiler path:", self._custom_path)
        layout.addLayout(extra_layout)

        info = QLabel("If you specify a custom path, it must accept standard LaTeX arguments.")
        info.setWordWrap(True)
        layout.addWidget(info)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._validate)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._chosen: CompilerCandidate | None = None

    def _validate(self) -> None:
        custom = self._custom_path.text().strip()
        if custom:
            path = Path(os.path.expanduser(custom))
            if not path.exists():
                QMessageBox.critical(self, "Invalid path", "The provided compiler path does not exist.")
                return
            if not path.is_file():
                QMessageBox.critical(self, "Invalid path", "Please provide a direct path to a compiler executable.")
                return
            self._chosen = candidate_from_executable(str(path), f"Custom ({path.name})")
            self.accept()
            return
        item = self._list.currentItem()
        if not item:
            QMessageBox.warning(self, "No selection", "Please choose a compiler to continue.")
            return
        self._chosen = item.data(Qt.UserRole)
        self.accept()

    def selected_compiler(self) -> CompilerCandidate | None:
        return self._chosen
