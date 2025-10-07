from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QWidget,
)


class FindReplaceBar(QWidget):
    find_next_requested = Signal(str, bool)
    find_previous_requested = Signal(str, bool)
    replace_requested = Signal(str, str, bool)
    replace_all_requested = Signal(str, str, bool)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setVisible(False)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(6)

        layout.addWidget(QLabel("Find:"))
        self._find_edit = QLineEdit()
        self._find_edit.setPlaceholderText("Search text...")
        self._find_edit.setFixedWidth(220)
        layout.addWidget(self._find_edit)

        layout.addWidget(QLabel("Replace:"))
        self._replace_edit = QLineEdit()
        self._replace_edit.setFixedWidth(220)
        layout.addWidget(self._replace_edit)

        self._case_box = QCheckBox("Match case")
        layout.addWidget(self._case_box)

        find_next_btn = QPushButton("Find Next")
        find_prev_btn = QPushButton("Find Prev")
        replace_btn = QPushButton("Replace")
        replace_all_btn = QPushButton("Replace All")

        for btn in (find_next_btn, find_prev_btn, replace_btn, replace_all_btn):
            btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            layout.addWidget(btn)

        layout.addStretch(1)

        find_next_btn.clicked.connect(lambda: self._emit_find(True))
        find_prev_btn.clicked.connect(lambda: self._emit_find(False))
        replace_btn.clicked.connect(self._emit_replace)
        replace_all_btn.clicked.connect(self._emit_replace_all)

    def toggle(self) -> None:
        self.setVisible(not self.isVisible())
        if self.isVisible():
            self._find_edit.setFocus()
            self._find_edit.selectAll()

    def show_and_focus(self) -> None:
        if not self.isVisible():
            self.setVisible(True)
        self._find_edit.setFocus()
        self._find_edit.selectAll()

    def _emit_find(self, forward: bool) -> None:
        pattern = self._find_edit.text()
        case_sensitive = self._case_box.isChecked()
        if forward:
            self.find_next_requested.emit(pattern, case_sensitive)
        else:
            self.find_previous_requested.emit(pattern, case_sensitive)

    def _emit_replace(self) -> None:
        pattern = self._find_edit.text()
        replacement = self._replace_edit.text()
        case_sensitive = self._case_box.isChecked()
        self.replace_requested.emit(pattern, replacement, case_sensitive)

    def _emit_replace_all(self) -> None:
        pattern = self._find_edit.text()
        replacement = self._replace_edit.text()
        case_sensitive = self._case_box.isChecked()
        self.replace_all_requested.emit(pattern, replacement, case_sensitive)
