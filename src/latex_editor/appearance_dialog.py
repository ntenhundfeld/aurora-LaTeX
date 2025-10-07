from __future__ import annotations

from typing import Dict

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QColorDialog,
    QWidget,
    QHBoxLayout,
)

from .editor_widget import DEFAULT_HIGHLIGHT_COLORS
from .theme import available_themes


class ColorSwatchButton(QPushButton):
    color_changed = Signal(str)

    def __init__(self, color: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._color = QColor(color)
        self._update_visual()
        self.clicked.connect(self._choose_color)

    def color(self) -> str:
        return self._color.name()

    def set_color(self, color: str) -> None:
        new_color = QColor(color)
        if new_color.isValid():
            self._color = new_color
            self._update_visual()

    def _choose_color(self) -> None:
        chosen = QColorDialog.getColor(self._color, self.window(), "Select Colour")
        if chosen.isValid():
            self._color = chosen
            self._update_visual()
            self.color_changed.emit(self.color())

    def _update_visual(self) -> None:
        text_color = "#000000" if self._color.lightness() > 128 else "#ffffff"
        self.setText(self._color.name().upper())
        self.setStyleSheet(
            f"background-color: {self._color.name()}; color: {text_color}; "
            "border: 1px solid rgba(0, 0, 0, 0.35); padding: 4px 10px;"
        )


class AppearanceDialog(QDialog):
    def __init__(self, current_theme: str, current_colors: Dict[str, str], parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Appearance Settings")
        self.resize(420, 320)
        self._theme = current_theme
        self._colors = {key: current_colors.get(key, default) for key, default in DEFAULT_HIGHLIGHT_COLORS.items()}

        layout = QVBoxLayout(self)
        theme_group = QButtonGroup(self)
        theme_group.setExclusive(True)

        layout.addWidget(QLabel("Theme"))
        theme_row = QHBoxLayout()
        for idx, theme_name in enumerate(available_themes()):
            button = QPushButton(theme_name.capitalize())
            button.setCheckable(True)
            button.setChecked(theme_name == current_theme)
            theme_group.addButton(button, idx)
            button.clicked.connect(lambda checked, name=theme_name: self._set_theme(name, emit=True) if checked else None)
            theme_row.addWidget(button)
        theme_row.addStretch(1)
        layout.addLayout(theme_row)

        layout.addWidget(QLabel("Syntax Highlight Colours"))
        form = QFormLayout()
        self._color_buttons: Dict[str, ColorSwatchButton] = {}
        for key, label in (
            ("command", "Commands"),
            ("math", "Math"),
            ("option", "Options"),
            ("comment", "Comments"),
            ("section", "Sections"),
        ):
            button = ColorSwatchButton(self._colors[key])
            self._color_buttons[key] = button
            form.addRow(label + ":", button)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        reset_btn = buttons.addButton("Reset Colours", QDialogButtonBox.ResetRole)
        reset_btn.clicked.connect(self._reset_colors)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    theme_changed = Signal(str)

    def _set_theme(self, theme: str, emit: bool = False) -> None:
        self._theme = theme
        if emit:
            self.theme_changed.emit(theme)

    def _reset_colors(self) -> None:
        for key, default in DEFAULT_HIGHLIGHT_COLORS.items():
            self._color_buttons[key].set_color(default)

    def selected_theme(self) -> str:
        return self._theme

    def selected_colors(self) -> Dict[str, str]:
        return {key: button.color() for key, button in self._color_buttons.items()}
