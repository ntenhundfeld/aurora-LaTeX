from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from PySide6.QtCore import QRect, QSize, Qt, QRegularExpression, Signal, QPoint
from PySide6.QtGui import (
    QColor,
    QFont,
    QPainter,
    QPalette,
    QTextCursor,
    QTextFormat,
    QSyntaxHighlighter,
    QTextCharFormat,
    QTextOption,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QTextEdit,
    QWidget,
)


@dataclass
class HighlightRange:
    start_line: int
    color: QColor


DEFAULT_HIGHLIGHT_COLORS = {
    "command": "#82aaff",
    "math": "#c3e88d",
    "option": "#89ddff",
    "comment": "#5c6370",
    "section": "#f78c6c",
}


@dataclass
class SuggestionItem:
    text: str
    description: str


BASE_COMMAND_SUGGESTIONS: list[SuggestionItem] = [
    SuggestionItem("\\section{}", "Section heading"),
    SuggestionItem("\\subsection{}", "Sub-section heading"),
    SuggestionItem("\\subsubsection{}", "Lower-level heading"),
    SuggestionItem("\\paragraph{}", "Paragraph heading"),
    SuggestionItem("\\textbf{}", "Bold text"),
    SuggestionItem("\\textit{}", "Italic text"),
    SuggestionItem("\\emph{}", "Emphasised text"),
    SuggestionItem("\\item ", "List item"),
    SuggestionItem("\\begin{itemize}", "Begin bullet list"),
    SuggestionItem("\\begin{enumerate}", "Begin numbered list"),
    SuggestionItem("\\begin{figure}", "Begin figure environment"),
    SuggestionItem("\\begin{table}", "Begin table environment"),
    SuggestionItem("\\begin{align}", "Begin align environment"),
    SuggestionItem("\\cite{}", "Citation"),
    SuggestionItem("\\ref{}", "Reference label"),
    SuggestionItem("\\label{}", "Create label"),
    SuggestionItem("\\frac{}{}", "Fraction (math)"),
]


COMMON_ENVIRONMENTS = [
    "abstract",
    "align",
    "align*",
    "cases",
    "equation",
    "equation*",
    "figure",
    "itemize",
    "enumerate",
    "table",
    "tabular",
    "theorem",
]


_BEGIN_END_PATTERN = re.compile(r"\\(begin|end)\{([^}]+)\}")


class LineNumberArea(QWidget):
    def __init__(self, editor: "LatexEditor") -> None:
        super().__init__(editor)
        self._editor = editor

    def sizeHint(self) -> QSize:  # type: ignore[override]
        return QSize(self._editor.line_number_area_width(), 0)

    def paintEvent(self, event) -> None:  # type: ignore[override]
        self._editor.paint_line_numbers(event)


class LatexSuggestionPopup(QListWidget):
    suggestionSelected = Signal(str)

    def __init__(self, parent: QWidget | None) -> None:
        super().__init__(parent)
        self.setWindowFlags(
            Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setFocusPolicy(Qt.NoFocus)
        self.setUniformItemSizes(True)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setMouseTracking(True)
        self.hide()
        self.itemActivated.connect(self._emit_selection)
        self.itemClicked.connect(self._emit_selection)

    def show_suggestions(self, items: list[SuggestionItem], position: QPoint) -> None:
        self.clear()
        for item in items:
            display = f"{item.text} — {item.description}" if item.description else item.text
            list_item = QListWidgetItem(display)
            list_item.setData(Qt.UserRole, item.text)
            if item.description:
                list_item.setToolTip(item.description)
            self.addItem(list_item)
        if not self.count():
            self.hide()
            return
        self.setCurrentRow(0)
        column_width = self.sizeHintForColumn(0)
        if column_width <= 0:
            column_width = 200
        width = max(220, column_width + 24)
        row_height = self.sizeHintForRow(0)
        if row_height <= 0:
            row_height = self.fontMetrics().height() + 6
        height = row_height * min(8, self.count()) + 8
        self.setFixedSize(width, height)
        self.move(position)
        self.show()
        self.raise_()

    def current_suggestion(self) -> Optional[str]:
        item = self.currentItem()
        if not item:
            return None
        return item.data(Qt.UserRole)

    def select_next(self) -> None:
        if self.count() == 0:
            return
        row = (self.currentRow() + 1) % self.count()
        self.setCurrentRow(row)

    def select_previous(self) -> None:
        if self.count() == 0:
            return
        row = (self.currentRow() - 1) % self.count()
        self.setCurrentRow(row)

    def _emit_selection(self, item: QListWidgetItem | None) -> None:
        if not item:
            return
        text = item.data(Qt.UserRole)
        if text:
            self.suggestionSelected.emit(text)
            self.hide()

class LatexSyntaxHighlighter(QSyntaxHighlighter):
    """Lightweight LaTeX syntax highlighting."""

    def __init__(self, document, color_scheme: Optional[dict[str, str]] = None) -> None:
        super().__init__(document)
        self._colors = dict(DEFAULT_HIGHLIGHT_COLORS)
        if color_scheme:
            self.set_color_scheme(color_scheme)
        else:
            self._build_rules()

    def set_color_scheme(self, colors: dict[str, str]) -> None:
        changed = False
        for key in DEFAULT_HIGHLIGHT_COLORS:
            value = colors.get(key)
            if isinstance(value, str) and value.startswith("#"):
                if self._colors.get(key) != value:
                    self._colors[key] = value
                    changed = True
        if changed:
            self._build_rules()
            self.rehighlight()

    def _format(self, color: str, weight: int | None = None, italic: bool = False) -> QTextCharFormat:
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(color))
        if weight is not None:
            fmt.setFontWeight(weight)
        fmt.setFontItalic(italic)
        return fmt

    def _build_rules(self) -> None:
        self._rules: list[tuple[QRegularExpression, QTextCharFormat]] = []
        command_format = self._format(self._colors["command"], weight=QFont.Bold)
        math_format = self._format(self._colors["math"])
        option_format = self._format(self._colors["option"])
        comment_format = self._format(self._colors["comment"], italic=True)
        section_format = self._format(self._colors["section"], weight=QFont.Bold)

        self._rules.append((QRegularExpression(r"\\[a-zA-Z@]+"), command_format))
        self._rules.append((QRegularExpression(r"\\\[[^\]]*\]"), option_format))
        self._rules.append((QRegularExpression(r"\\\([^\)]*\)"), math_format))
        self._rules.append((QRegularExpression(r"\$[^$]*\$"), math_format))
        self._rules.append((QRegularExpression(r"\\begin\{[^}]+\}|\\end\{[^}]+\}"), section_format))
        self._comment_re = QRegularExpression(r"%.*$")
        self._comment_format = comment_format

    def highlightBlock(self, text: str) -> None:  # type: ignore[override]
        for pattern, fmt in self._rules:
            match_iter = pattern.globalMatch(text)
            while match_iter.hasNext():
                match = match_iter.next()
                self.setFormat(match.capturedStart(), match.capturedLength(), fmt)

        comment_match = self._comment_re.match(text)
        if comment_match.hasMatch():
            start = comment_match.capturedStart()
            length = len(text) - start
            self.setFormat(start, length, self._comment_format)


class LatexEditor(QPlainTextEdit):
    """Plain text editor widget with line numbers and LaTeX niceties."""

    currentLineChanged = Signal(int)

    def __init__(
        self,
        parent=None,
        color_scheme: Optional[dict[str, str]] = None,
        wrap_enabled: bool = False,
    ) -> None:
        super().__init__(parent)
        self._line_number_area = LineNumberArea(self)
        self._highlighter = LatexSyntaxHighlighter(self.document(), color_scheme)
        self._error_highlight: Optional[HighlightRange] = None
        self._suggestion_popup = LatexSuggestionPopup(self)
        self._suggestion_popup.suggestionSelected.connect(self._insert_suggestion)
        self._suggestion_anchor: Optional[int] = None
        self._wrap_enabled = wrap_enabled
        self._init_font()
        self.set_line_wrap(self._wrap_enabled)
        self.blockCountChanged.connect(self._update_line_number_area_width)
        self.updateRequest.connect(self._update_line_number_area)
        self.cursorPositionChanged.connect(self._highlight_current_line)
        self.cursorPositionChanged.connect(self._emit_current_line)
        self._update_line_number_area_width(0)
        self._highlight_current_line()

    def _init_font(self) -> None:
        editor_font = QFont("JetBrains Mono", 12)
        editor_font.setStyleHint(QFont.Monospace)
        editor_font.setFixedPitch(True)
        self.setFont(editor_font)
        metrics = self.fontMetrics()
        self.setTabStopDistance(4 * metrics.horizontalAdvance(" "))

    def line_number_area_width(self) -> int:
        digits = len(str(max(1, self.blockCount())))
        space = 3 + self.fontMetrics().horizontalAdvance("9") * digits
        return space

    def _update_line_number_area_width(self, _new_block_count: int) -> None:
        self.setViewportMargins(self.line_number_area_width(), 0, 0, 0)

    def _update_line_number_area(self, rect: QRect, dy: int) -> None:
        if dy:
            self._line_number_area.scroll(0, dy)
        else:
            self._line_number_area.update(0, rect.y(), self._line_number_area.width(), rect.height())
        if rect.contains(self.viewport().rect()):
            self._update_line_number_area_width(0)

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        cr = self.contentsRect()
        self._line_number_area.setGeometry(QRect(cr.left(), cr.top(), self.line_number_area_width(), cr.height()))

    def paint_line_numbers(self, event) -> None:
        painter = QPainter(self._line_number_area)
        palette = self.palette()
        bg_color = palette.color(QPalette.AlternateBase)
        painter.fillRect(event.rect(), bg_color)

        block = self.firstVisibleBlock()
        block_number = block.blockNumber()
        top = int(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + int(self.blockBoundingRect(block).height())

        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                number = str(block_number + 1)
                painter.setPen(palette.color(QPalette.Mid))
                painter.drawText(0, top, self._line_number_area.width() - 6, self.fontMetrics().height(), Qt.AlignRight, number)
            block = block.next()
            top = bottom
            bottom = top + int(self.blockBoundingRect(block).height())
            block_number += 1

    def _highlight_current_line(self) -> None:
        extra_selections: list[QTextEdit.ExtraSelection] = []

        if not self.isReadOnly():
            selection = QTextEdit.ExtraSelection()
            line_color = QColor(self.palette().color(QPalette.Highlight))
            line_color.setAlpha(40)
            selection.format.setBackground(line_color)
            selection.format.setProperty(QTextFormat.FullWidthSelection, True)
            selection.cursor = self.textCursor()
            selection.cursor.clearSelection()
            extra_selections.append(selection)

        if self._error_highlight:
            selection = QTextEdit.ExtraSelection()
            selection.format.setBackground(self._error_highlight.color)
            selection.format.setProperty(QTextFormat.FullWidthSelection, True)
            cursor = QTextCursor(self.document().findBlockByNumber(self._error_highlight.start_line))
            selection.cursor = cursor
            selection.cursor.clearSelection()
            extra_selections.append(selection)

        self.setExtraSelections(extra_selections)

    def _emit_current_line(self) -> None:
        self.currentLineChanged.emit(self.textCursor().blockNumber() + 1)

    def line_number_area(self) -> QWidget:
        return self._line_number_area

    def goto_line(self, line_number: int) -> None:
        block = self.document().findBlockByNumber(max(0, line_number - 1))
        if block.isValid():
            cursor = QTextCursor(block)
            self.setTextCursor(cursor)
            self.centerCursor()

    def set_error_highlight(self, line_number: Optional[int]) -> None:
        if line_number is None:
            self._error_highlight = None
        else:
            start_line = line_number - 1
            if self._error_highlight and self._error_highlight.start_line == start_line:
                self._error_highlight.color = self._error_color()
            else:
                self._error_highlight = HighlightRange(start_line=start_line, color=self._error_color())
                self.goto_line(line_number)
        self._highlight_current_line()

    def _error_color(self) -> QColor:
        color = QColor(self.palette().color(QPalette.Highlight))
        color.setAlpha(120)
        return color

    def current_error_line(self) -> Optional[int]:
        if self._error_highlight is None:
            return None
        return self._error_highlight.start_line + 1

    def set_syntax_colors(self, colors: dict[str, str]) -> None:
        self._highlighter.set_color_scheme(colors)

    def wrap_enabled(self) -> bool:
        return self._wrap_enabled

    def set_line_wrap(self, enabled: bool) -> None:
        self._wrap_enabled = enabled
        mode = QPlainTextEdit.WidgetWidth if enabled else QPlainTextEdit.NoWrap
        self.setLineWrapMode(mode)
        if enabled:
            self.setWordWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        else:
            self.setWordWrapMode(QTextOption.NoWrap)
        self._update_line_number_area_width(0)

    def keyPressEvent(self, event) -> None:  # type: ignore[override]
        if self._suggestion_popup.isVisible():
            if event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Tab):
                suggestion = self._suggestion_popup.current_suggestion()
                if suggestion:
                    self._insert_suggestion(suggestion)
                    return
            elif event.key() == Qt.Key_Escape:
                self._hide_suggestions()
                return
            elif event.key() == Qt.Key_Down:
                self._suggestion_popup.select_next()
                return
            elif event.key() == Qt.Key_Up:
                self._suggestion_popup.select_previous()
                return
            elif event.key() in (Qt.Key_Left, Qt.Key_Right):
                self._hide_suggestions()

        if event.key() == Qt.Key_Tab and event.modifiers() & Qt.ShiftModifier:
            self._unindent_selection()
            return
        if event.key() == Qt.Key_Tab:
            self._indent_selection()
            return

        if (
            event.text() == "\\"
            and not event.modifiers() & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier)
        ):
            super().keyPressEvent(event)
            if not self._should_ignore_backslash():
                self._trigger_suggestions()
            else:
                self._hide_suggestions()
            return

        super().keyPressEvent(event)

        if self._suggestion_popup.isVisible():
            self._update_suggestion_popup()

    def focusOutEvent(self, event) -> None:  # type: ignore[override]
        super().focusOutEvent(event)
        self._hide_suggestions()

    def _indent_selection(self) -> None:
        cursor = self.textCursor()
        if not cursor.hasSelection():
            cursor.insertText("    ")
            return
        start = cursor.selectionStart()
        end = cursor.selectionEnd()
        cursor.setPosition(start)
        while cursor.position() <= end:
            cursor.movePosition(QTextCursor.StartOfLine)
            cursor.insertText("    ")
            if cursor.atEnd():
                break
            cursor.movePosition(QTextCursor.Down)
            end += 4
        self.setTextCursor(cursor)

    def _unindent_selection(self) -> None:
        cursor = self.textCursor()
        if not cursor.hasSelection():
            cursor.movePosition(QTextCursor.StartOfLine)
            cursor.movePosition(QTextCursor.Right, QTextCursor.KeepAnchor, 4)
            if cursor.selectedText() == "    ":
                cursor.removeSelectedText()
            return
        start = cursor.selectionStart()
        end = cursor.selectionEnd()
        cursor.setPosition(start)
        while cursor.position() <= end:
            cursor.movePosition(QTextCursor.StartOfLine)
            cursor.movePosition(QTextCursor.Right, QTextCursor.KeepAnchor, 4)
            if cursor.selectedText() == "    ":
                cursor.removeSelectedText()
                end -= 4
            if cursor.atEnd():
                break
            cursor.setPosition(cursor.position(), QTextCursor.MoveAnchor)
            cursor.movePosition(QTextCursor.Down)
        self.setTextCursor(cursor)

    def _hide_suggestions(self) -> None:
        self._suggestion_popup.hide()
        self._suggestion_anchor = None

    def _popup_position(self) -> QPoint:
        rect = self.cursorRect()
        global_pos = self.mapToGlobal(rect.bottomLeft())
        global_pos.setY(global_pos.y() + 4)
        return global_pos

    def _should_ignore_backslash(self) -> bool:
        cursor = self.textCursor()
        pos = cursor.position()
        if pos >= 2:
            prev_char = self.document().characterAt(pos - 2)
            if prev_char == "\\":
                return True
        return False

    def _trigger_suggestions(self) -> None:
        info = self._current_command_info()
        if not info:
            self._hide_suggestions()
            return
        start, prefix = info
        suggestions = self._build_suggestions(prefix)
        if not suggestions:
            self._hide_suggestions()
            return
        self._suggestion_anchor = start
        self._suggestion_popup.show_suggestions(suggestions, self._popup_position())

    def _update_suggestion_popup(self) -> None:
        info = self._current_command_info()
        if not info:
            self._hide_suggestions()
            return
        start, prefix = info
        suggestions = self._build_suggestions(prefix)
        if not suggestions:
            self._hide_suggestions()
            return
        self._suggestion_anchor = start
        self._suggestion_popup.show_suggestions(suggestions, self._popup_position())

    def _insert_suggestion(self, text: str) -> None:
        if self._suggestion_anchor is None:
            return
        cursor = self.textCursor()
        current_pos = cursor.position()
        cursor.setPosition(self._suggestion_anchor)
        cursor.setPosition(current_pos, QTextCursor.KeepAnchor)
        cursor.removeSelectedText()
        cursor.insertText(text)
        self.setTextCursor(cursor)
        if text.endswith("{}"):
            cursor = self.textCursor()
            cursor.movePosition(QTextCursor.Left)
            self.setTextCursor(cursor)
        self._hide_suggestions()

    def _current_command_info(self) -> Optional[tuple[int, str]]:
        cursor = self.textCursor()
        pos = cursor.position()
        if pos == 0:
            return None
        text = self.toPlainText()
        start = pos - 1
        while start >= 0:
            ch = text[start]
            if ch == "\\":
                if self._is_in_comment(text, start):
                    return None
                return start, text[start:pos]
            if ch.isalpha() or ch in {"*", "{"}:
                start -= 1
                continue
            if ch in {" ", "\t", "\n", "\r"}:
                break
            break
        return None

    def _is_in_comment(self, text: str, position: int) -> bool:
        line_start = text.rfind("\n", 0, position) + 1
        percent_index = text.find("%", line_start, position)
        return percent_index != -1

    def _pending_environment(self) -> Optional[str]:
        text = self.toPlainText()
        cursor_pos = self.textCursor().position()
        snippet = text[:cursor_pos]
        stack: list[str] = []
        for match in _BEGIN_END_PATTERN.finditer(snippet):
            env_type, env_name = match.group(1), match.group(2)
            if self._is_in_comment(snippet, match.start()):
                continue
            if env_type == "begin":
                stack.append(env_name)
            else:
                if stack and stack[-1] == env_name:
                    stack.pop()
        return stack[-1] if stack else None

    def _build_suggestions(self, prefix: str) -> list[SuggestionItem]:
        suggestions: list[SuggestionItem] = []
        seen: set[str] = set()
        pending_env = self._pending_environment()

        def add(item: SuggestionItem) -> None:
            if item.text not in seen:
                suggestions.append(item)
                seen.add(item.text)

        if prefix == "\\" and pending_env:
            add(SuggestionItem(f"\\end{{{pending_env}}}", f"Close {pending_env} environment"))

        if prefix.startswith("\\end"):
            partial = ""
            if prefix.startswith("\\end{"):
                partial = prefix[5:]
            env_candidates: list[str] = []
            if pending_env:
                env_candidates.append(pending_env)
            env_candidates.extend(COMMON_ENVIRONMENTS)
            for env in env_candidates:
                if not partial or env.startswith(partial):
                    add(SuggestionItem(f"\\end{{{env}}}", f"Close {env} environment"))
            return suggestions

        if prefix.startswith("\\begin{"):
            partial = prefix[len("\\begin{") :]
            for env in COMMON_ENVIRONMENTS:
                if env.startswith(partial):
                    add(SuggestionItem(f"\\begin{{{env}}}", f"Begin {env} environment"))
            return suggestions

        lower_prefix = prefix.lower()
        for item in BASE_COMMAND_SUGGESTIONS:
            if item.text.startswith(prefix):
                add(item)
            elif prefix == "\\" and item.text.startswith("\\"):
                add(item)
            elif lower_prefix != "\\" and item.text.lower().startswith(lower_prefix):
                add(item)

        return suggestions
