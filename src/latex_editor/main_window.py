from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QDir, QPointF, QRectF, Qt, QUrl, QTimer
from PySide6.QtGui import (
    QAction,
    QCloseEvent,
    QKeySequence,
    QDesktopServices,
    QColor,
    QIcon,
    QPalette,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QShortcut,
    QTextCursor,
    QTextDocument,
)
from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFileSystemModel,
    QHeaderView,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QStyle,
    QAbstractItemView,
    QTreeView,
    QSplitter,
    QTextEdit,
    QHBoxLayout,
    QVBoxLayout,
    QWidget,
)

from .compiler import (
    CompilationResult,
    CompilerCandidate,
    LatexCompiler,
    available_compilers,
    candidate_from_executable,
)
from .appearance_dialog import AppearanceDialog
from .dialogs import CompilerSettingsDialog, TemplateDialog
from .editor_widget import LatexEditor, DEFAULT_HIGHLIGHT_COLORS
from .find_widget import FindReplaceBar
from .downloads import DownloadCancelled, DownloadError, download_tectonic
from .settings import AppSettings
from .templates import TEMPLATES, default_template_key
from .theme import apply_theme


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Aurora LaTeX Editor")
        self.resize(1300, 820)
        self._settings = AppSettings()
        self._syntax_colors = self._settings.syntax_colors()
        wrap_default = self._settings.wrap_lines()
        self._editor = LatexEditor(color_scheme=self._syntax_colors, wrap_enabled=wrap_default)
        self._pdf_document = QPdfDocument(self)
        self._pdf_view = QPdfView(self)
        self._pdf_view.setDocument(self._pdf_document)
        self._pdf_view.setPageMode(QPdfView.PageMode.MultiPage)
        self._pdf_view.setZoomMode(QPdfView.ZoomMode.FitToWidth)
        self._log_output = QTextEdit()
        self._log_output.setReadOnly(True)
        self._find_bar = FindReplaceBar()
        self._compiler = LatexCompiler(self)
        self._apply_preferred_compiler()
        app = QApplication.instance()
        if app:
            self._active_theme = apply_theme(app, self._settings.theme())
        else:
            self._active_theme = "dark"
        self._file_model = QFileSystemModel(self)
        self._file_model.setFilter(QDir.AllEntries | QDir.NoDotAndDotDot)
        self._file_model.setNameFilterDisables(False)
        self._file_model.setRootPath(str(Path.home()))
        self._file_tree = QTreeView()
        self._file_tree.setModel(self._file_model)
        self._file_tree.setHeaderHidden(True)
        self._file_tree.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self._file_tree.setExpandsOnDoubleClick(True)
        self._file_tree.setSelectionBehavior(QTreeView.SelectItems)
        self._file_tree.setAnimated(True)
        self._file_tree.setRootIndex(self._file_model.index(str(Path.home())))
        for column in range(1, self._file_model.columnCount()):
            self._file_tree.setColumnHidden(column, True)
        self._file_tree.header().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self._current_file: Optional[Path] = None
        self._build_dir: Optional[Path] = None
        self._project_dir: Optional[Path] = None
        self._setup_actions()
        self._setup_layout()
        self._setup_menus_and_toolbar()
        self._connect_signals()
        self.statusBar().showMessage("Ready")
        if not self._prompt_startup_action():
            QTimer.singleShot(0, self.close)
            return
        self._update_status()
        self._ensure_compiler_ready()

    # region setup
    def _setup_layout(self) -> None:
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(6)
        layout.addWidget(self._find_bar)

        self._file_panel = QWidget()
        file_panel_layout = QVBoxLayout(self._file_panel)
        file_panel_layout.setContentsMargins(0, 0, 0, 0)
        file_panel_layout.setSpacing(4)

        file_header = QHBoxLayout()
        self._file_header_label = QLabel("Project Files")
        file_header.addWidget(self._file_header_label)
        file_header.addStretch(1)
        file_panel_layout.addLayout(file_header)

        self._file_placeholder = QLabel("Save your document to manage project resources.")
        self._file_placeholder.setAlignment(Qt.AlignCenter)
        self._file_placeholder.setWordWrap(True)

        file_panel_layout.addWidget(self._file_placeholder)
        file_panel_layout.addWidget(self._file_tree, 1)

        file_buttons = QHBoxLayout()
        self._new_file_button = QPushButton("New File…")
        self._new_file_button.clicked.connect(self._create_project_file)
        self._import_file_button = QPushButton("Add File…")
        self._import_file_button.clicked.connect(self._import_files_into_project)
        file_buttons.addWidget(self._new_file_button)
        file_buttons.addWidget(self._import_file_button)
        file_panel_layout.addLayout(file_buttons)

        primary_splitter = QSplitter(Qt.Horizontal)
        primary_splitter.addWidget(self._editor)
        primary_splitter.addWidget(self._pdf_view)
        primary_splitter.setSizes([750, 550])

        bottom_splitter = QSplitter(Qt.Vertical)
        bottom_splitter.addWidget(primary_splitter)
        bottom_splitter.addWidget(self._log_output)
        bottom_splitter.setSizes([720, 160])

        workspace_splitter = QSplitter(Qt.Horizontal)
        workspace_splitter.addWidget(self._file_panel)
        workspace_splitter.addWidget(bottom_splitter)
        workspace_splitter.setSizes([260, 1040])
        layout.addWidget(workspace_splitter)
        self.setCentralWidget(container)
        self._update_project_ui_state()

    def _setup_actions(self) -> None:
        self._new_action = QAction("New", self)
        self._new_action.setShortcut(QKeySequence.New)

        self._open_action = QAction("Open…", self)
        self._open_action.setShortcut(QKeySequence.Open)

        self._save_action = QAction("Save", self)
        self._save_action.setShortcut(QKeySequence.Save)

        self._save_as_action = QAction("Save As…", self)
        self._save_as_action.setShortcut(QKeySequence.SaveAs)

        self._export_pdf_action = QAction("Open PDF", self)
        self._export_pdf_action.setStatusTip("Open the compiled PDF in an external viewer")

        self._compile_action = QAction("Compile", self)
        self._compile_action.setShortcut(QKeySequence("Ctrl+Shift+B"))

        self._stop_compile_action = QAction("Stop", self)
        self._stop_compile_action.setEnabled(False)

        self._find_action = QAction("Find", self)
        self._find_action.setShortcut(QKeySequence.Find)

        self._replace_action = QAction("Replace", self)
        self._replace_action.setShortcut(QKeySequence.Replace)

        self._preferences_action = QAction("Compiler Preferences…", self)

        self._appearance_action = QAction("Appearance…", self)

        self._new_project_file_action = QAction("New Project File…", self)
        self._new_project_file_action.setEnabled(False)

        self._add_project_file_action = QAction("Add Existing File…", self)
        self._add_project_file_action.setEnabled(False)

        self._wrap_text_action = QAction("Wrap Text", self)
        self._wrap_text_action.setCheckable(True)
        self._wrap_text_action.setChecked(self._editor.wrap_enabled())

        self._zoom_in_action = QAction("Zoom In", self)
        self._zoom_in_action.setShortcut(QKeySequence.ZoomIn)

        self._zoom_out_action = QAction("Zoom Out", self)
        self._zoom_out_action.setShortcut(QKeySequence.ZoomOut)

        # editing actions
        self._undo_action = QAction("Undo", self)
        self._undo_action.setShortcut(QKeySequence.Undo)

        self._redo_action = QAction("Redo", self)
        self._redo_action.setShortcut(QKeySequence.Redo)

        self._cut_action = QAction("Cut", self)
        self._cut_action.setShortcut(QKeySequence.Cut)

        self._copy_action = QAction("Copy", self)
        self._copy_action.setShortcut(QKeySequence.Copy)

        self._paste_action = QAction("Paste", self)
        self._paste_action.setShortcut(QKeySequence.Paste)

        self._select_all_action = QAction("Select All", self)
        self._select_all_action.setShortcut(QKeySequence.SelectAll)

        style = self.style()
        self._new_action.setIcon(style.standardIcon(QStyle.SP_FileIcon))
        self._open_action.setIcon(style.standardIcon(QStyle.SP_DialogOpenButton))
        self._save_action.setIcon(style.standardIcon(QStyle.SP_DialogSaveButton))
        self._save_as_action.setIcon(style.standardIcon(QStyle.SP_DialogSaveButton))
        self._update_action_icons()

    def _setup_menus_and_toolbar(self) -> None:
        menu_bar = self.menuBar()
        file_menu = menu_bar.addMenu("File")
        file_menu.addAction(self._new_action)
        file_menu.addAction(self._open_action)
        file_menu.addSeparator()
        file_menu.addAction(self._save_action)
        file_menu.addAction(self._save_as_action)
        file_menu.addSeparator()
        file_menu.addAction(self._new_project_file_action)
        file_menu.addAction(self._add_project_file_action)
        file_menu.addSeparator()
        file_menu.addAction(self._export_pdf_action)
        file_menu.addSeparator()
        file_menu.addAction(self._preferences_action)
        file_menu.addSeparator()
        file_menu.addAction("Quit", self.close)

        edit_menu = menu_bar.addMenu("Edit")
        edit_menu.addAction(self._find_action)
        edit_menu.addAction(self._replace_action)
        edit_menu.addSeparator()
        edit_menu.addAction(self._undo_action)
        edit_menu.addAction(self._redo_action)
        edit_menu.addSeparator()
        edit_menu.addAction(self._cut_action)
        edit_menu.addAction(self._copy_action)
        edit_menu.addAction(self._paste_action)
        edit_menu.addSeparator()
        edit_menu.addAction(self._select_all_action)

        build_menu = menu_bar.addMenu("Build")
        build_menu.addAction(self._compile_action)
        build_menu.addAction(self._stop_compile_action)

        view_menu = menu_bar.addMenu("View")
        view_menu.addAction(self._zoom_in_action)
        view_menu.addAction(self._zoom_out_action)
        view_menu.addSeparator()
        view_menu.addAction(self._appearance_action)
        view_menu.addAction(self._wrap_text_action)

        toolbar = self.addToolBar("Main")
        toolbar.setMovable(False)
        for action in (
            self._new_action,
            self._open_action,
            self._save_action,
            self._compile_action,
            self._stop_compile_action,
        ):
            toolbar.addAction(action)
        toolbar.addSeparator()
        toolbar.addAction(self._export_pdf_action)

    # endregion setup

    def _connect_signals(self) -> None:
        self._new_action.triggered.connect(self._new_document)
        self._open_action.triggered.connect(self._open_document)
        self._save_action.triggered.connect(self._save_document)
        self._save_as_action.triggered.connect(self._save_document_as)
        self._compile_action.triggered.connect(self._run_compile)
        self._stop_compile_action.triggered.connect(self._compiler.stop)
        self._export_pdf_action.triggered.connect(self._open_pdf_externally)
        self._preferences_action.triggered.connect(self._show_preferences)
        self._appearance_action.triggered.connect(self._show_appearance_dialog)
        self._new_project_file_action.triggered.connect(self._create_project_file)
        self._add_project_file_action.triggered.connect(self._import_files_into_project)
        self._wrap_text_action.toggled.connect(self._set_wrap_enabled)
        self._zoom_in_action.triggered.connect(lambda: self._pdf_view.setZoomFactor(self._pdf_view.zoomFactor() * 1.1))
        self._zoom_out_action.triggered.connect(lambda: self._pdf_view.setZoomFactor(self._pdf_view.zoomFactor() / 1.1))
        self._find_action.triggered.connect(self._find_bar.show_and_focus)
        self._replace_action.triggered.connect(self._find_bar.show_and_focus)

        self._find_bar.find_next_requested.connect(lambda text, case: self._find(text, forward=True, case_sensitive=case))
        self._find_bar.find_previous_requested.connect(lambda text, case: self._find(text, forward=False, case_sensitive=case))
        self._find_bar.replace_requested.connect(self._replace_once)
        self._find_bar.replace_all_requested.connect(self._replace_all)

        self._escape_find_shortcut = QShortcut(QKeySequence('Escape'), self)
        self._escape_find_shortcut.activated.connect(lambda: self._find_bar.setVisible(False) if self._find_bar.isVisible() else None)

        self._undo_action.triggered.connect(self._editor.undo)
        self._redo_action.triggered.connect(self._editor.redo)
        self._cut_action.triggered.connect(self._editor.cut)
        self._copy_action.triggered.connect(self._editor.copy)
        self._paste_action.triggered.connect(self._editor.paste)
        self._select_all_action.triggered.connect(self._editor.selectAll)

        self._editor.undoAvailable.connect(self._undo_action.setEnabled)
        self._editor.redoAvailable.connect(self._redo_action.setEnabled)
        self._editor.copyAvailable.connect(self._cut_action.setEnabled)
        self._editor.copyAvailable.connect(self._copy_action.setEnabled)
        self._paste_action.setEnabled(True)
        self._undo_action.setEnabled(False)
        self._redo_action.setEnabled(False)
        self._cut_action.setEnabled(False)
        self._copy_action.setEnabled(False)

        self._editor.document().modificationChanged.connect(self._update_window_title)
        self._editor.currentLineChanged.connect(self._update_status)
        self._editor.textChanged.connect(self._update_status)

        self._compiler.log_chunk.connect(self._append_log)
        self._compiler.finished.connect(self._compilation_finished)
        self._compiler.started.connect(lambda _: self._set_compiling(True))

        self._file_tree.doubleClicked.connect(self._on_project_item_activated)
        self._file_tree.activated.connect(self._on_project_item_activated)

    # region file handling
    def _new_document(self) -> bool:
        if not self._confirm_discard_changes():
            return False
        dialog = TemplateDialog(self)
        if dialog.exec() == TemplateDialog.Accepted:
            template_key = dialog.selected_template_key() or default_template_key()
            self._load_template(template_key)
            self._current_file = None
            self._build_dir = None
            self._clear_project_dir()
            self._update_window_title()
            return True
        return False

    def _load_template(self, template_key: str) -> None:
        template = TEMPLATES.get(template_key)
        if not template:
            template = TEMPLATES[default_template_key()]
        self._editor.setPlainText(template.content)
        self._editor.document().setModified(False)
        self._update_status()

    def _confirm_discard_changes(self) -> bool:
        if not self._editor.document().isModified():
            return True
        choice = QMessageBox.question(
            self,
            "Unsaved changes",
            "Your document has unsaved changes. Do you want to save them before continuing?",
            QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
        )
        if choice == QMessageBox.Save:
            return self._save_document()
        if choice == QMessageBox.Cancel:
            return False
        return True

    def _open_document(self) -> bool:
        if not self._confirm_discard_changes():
            return False
        start_dir = str(self._settings.last_directory())
        path, _ = QFileDialog.getOpenFileName(self, "Open LaTeX file", start_dir, "LaTeX Files (*.tex)")
        if not path:
            return False
        tex_path = Path(path)
        return self._load_tex_file(tex_path)

    def _load_tex_file(self, tex_path: Path) -> bool:
        try:
            content = tex_path.read_text(encoding="utf-8")
        except OSError as exc:
            QMessageBox.critical(self, "Open failed", f"Could not read file:\n{exc}")
            return False
        self._editor.setPlainText(content)
        self._editor.document().setModified(False)
        self._current_file = tex_path
        self._build_dir = tex_path.parent / "build"
        self._settings.set_last_directory(tex_path.parent)
        self._set_project_dir(tex_path.parent)
        self._update_window_title()
        self.statusBar().showMessage(f"Opened {tex_path.name}", 4000)
        self._update_status()
        return True

    def _save_document(self) -> bool:
        if self._current_file is None:
            return self._save_document_as()
        try:
            self._current_file.write_text(self._editor.toPlainText(), encoding="utf-8")
        except OSError as exc:
            QMessageBox.critical(self, "Save failed", f"Could not write file:\n{exc}")
            return False
        self._editor.document().setModified(False)
        self.statusBar().showMessage("Document saved", 4000)
        return True

    def _save_document_as(self) -> bool:
        start_dir = str(self._settings.last_directory())
        path, _ = QFileDialog.getSaveFileName(self, "Save LaTeX file", start_dir, "LaTeX Files (*.tex)")
        if not path:
            return False
        tex_path = Path(path)
        if tex_path.suffix.lower() != ".tex":
            tex_path = tex_path.with_suffix(".tex")
        try:
            tex_path.write_text(self._editor.toPlainText(), encoding="utf-8")
        except OSError as exc:
            QMessageBox.critical(self, "Save failed", f"Could not write file:\n{exc}")
            return False
        self._current_file = tex_path
        self._settings.set_last_directory(tex_path.parent)
        self._set_project_dir(tex_path.parent)
        self._editor.document().setModified(False)
        self._update_window_title()
        self.statusBar().showMessage(f"Saved {tex_path.name}", 4000)
        return True

    def _set_project_dir(self, directory: Path) -> None:
        directory = directory.resolve()
        if not directory.exists():
            directory.mkdir(parents=True, exist_ok=True)
        self._project_dir = directory
        root_index = self._file_model.setRootPath(str(directory))
        self._file_tree.setRootIndex(root_index)
        self._file_tree.expand(root_index)
        self._file_tree.scrollTo(root_index)
        self._update_project_ui_state()

    def _clear_project_dir(self) -> None:
        self._project_dir = None
        home_index = self._file_model.setRootPath(str(Path.home()))
        self._file_tree.setRootIndex(home_index)
        self._update_project_ui_state()

    def _update_project_ui_state(self) -> None:
        has_project = self._project_dir is not None
        self._file_tree.setVisible(has_project)
        self._file_placeholder.setVisible(not has_project)
        self._new_file_button.setEnabled(has_project)
        self._import_file_button.setEnabled(has_project)
        self._new_project_file_action.setEnabled(has_project)
        self._add_project_file_action.setEnabled(has_project)
        if has_project:
            assert self._project_dir is not None
            self._file_header_label.setText(f"Project Files — {self._project_dir.name}")
        else:
            self._file_header_label.setText("Project Files")

    def _set_wrap_enabled(self, enabled: bool) -> None:
        self._editor.set_line_wrap(enabled)
        self._settings.set_wrap_lines(enabled)

    def _import_files_into_project(self) -> None:
        if not self._project_dir:
            QMessageBox.information(self, "No project", "Save your document to enable project file management.")
            return
        start_dir = str(self._project_dir)
        paths, _ = QFileDialog.getOpenFileNames(self, "Add Files to Project", start_dir)
        if not paths:
            return
        added = 0
        for file_str in paths:
            src = Path(file_str)
            if not src.exists():
                continue
            dest = self._project_dir / src.name
            if dest.exists():
                answer = QMessageBox.question(
                    self,
                    "Overwrite file?",
                    f"{dest.name} already exists in the project. Overwrite it?",
                    QMessageBox.Yes | QMessageBox.No,
                )
                if answer != QMessageBox.Yes:
                    continue
            try:
                shutil.copy2(src, dest)
            except OSError as exc:
                QMessageBox.warning(self, "Copy failed", f"Could not add {src.name}:\n{exc}")
            else:
                added += 1
        if added:
            self.statusBar().showMessage(f"Added {added} file(s) to the project", 4000)

    def _create_project_file(self) -> None:
        if not self._project_dir:
            QMessageBox.information(self, "No project", "Save your document to enable project file management.")
            return
        filename, ok = QInputDialog.getText(self, "New Project File", "Enter file name:")
        if not ok or not filename.strip():
            return
        name = filename.strip()
        if any(sep in name for sep in (os.sep, "/", "\\")):
            QMessageBox.warning(self, "Invalid name", "File name cannot contain directory separators.")
            return
        dest = (self._project_dir / name).resolve()
        if not str(dest).startswith(str(self._project_dir)):
            QMessageBox.warning(self, "Invalid path", "File must reside inside the project directory.")
            return
        if dest.exists():
            answer = QMessageBox.question(
                self,
                "Overwrite file?",
                f"{dest.name} already exists. Overwrite it?",
                QMessageBox.Yes | QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text("", encoding="utf-8")
        except OSError as exc:
            QMessageBox.critical(self, "Create failed", f"Could not create file:\n{exc}")
            return
        self.statusBar().showMessage(f"Created {dest.name}", 4000)
        if dest.suffix.lower() == ".tex" and self._confirm_discard_changes():
            self._load_tex_file(dest)

    def _on_project_item_activated(self, index) -> None:
        if not index.isValid():
            return
        path = Path(self._file_model.filePath(index))
        if path.is_dir():
            return
        if path.suffix.lower() == ".tex":
            if self._current_file and path == self._current_file:
                return
            if not self._confirm_discard_changes():
                return
            self._load_tex_file(path)
        else:
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
                QMessageBox.warning(self, "Open failed", f"Could not open {path.name} with the system handler.")

    def _prompt_startup_action(self) -> bool:
        startup_box = QMessageBox(self)
        startup_box.setWindowTitle("Welcome to Aurora")
        startup_box.setText("How would you like to get started?")
        new_button = startup_box.addButton("New Project…", QMessageBox.AcceptRole)
        open_button = startup_box.addButton("Open Project…", QMessageBox.ActionRole)
        startup_box.addButton(QMessageBox.Cancel)
        startup_box.setDefaultButton(new_button)
        startup_box.exec()
        clicked = startup_box.clickedButton()
        if clicked == new_button:
            return self._new_document()
        if clicked == open_button:
            return self._open_document()
        return False

    def _update_window_title(self) -> None:
        name = self._current_file.name if self._current_file else "Untitled.tex"
        if self._editor.document().isModified():
            name += "*"
        self.setWindowTitle(f"{name} — Aurora LaTeX Editor")

    # endregion file handling

    # region compile
    def _run_compile(self) -> None:
        if self._current_file is None:
            if not self._save_document_as():
                return
        if self._current_file is None:
            return
        tex_path = self._current_file
        self._build_dir = tex_path.parent / "build"
        self._log_output.clear()
        self._editor.set_error_highlight(None)
        self.statusBar().showMessage("Compiling…")
        self._compiler.compile(tex_path, self._build_dir)

    def _set_compiling(self, is_compiling: bool) -> None:
        self._compile_action.setEnabled(not is_compiling)
        self._stop_compile_action.setEnabled(is_compiling)

    def _append_log(self, text: str) -> None:
        self._log_output.moveCursor(QTextCursor.MoveOperation.End)
        self._log_output.insertPlainText(text)
        self._log_output.moveCursor(QTextCursor.MoveOperation.End)
        self._log_output.ensureCursorVisible()

    def _compilation_finished(self, result: CompilationResult) -> None:
        self._set_compiling(False)
        if result.error_line is not None:
            self._editor.set_error_highlight(result.error_line)
        else:
            self._editor.set_error_highlight(None)
        if result.success and result.pdf_path:
            load_result = self._pdf_document.load(str(result.pdf_path))
            if load_result == QPdfDocument.Error.NoError:
                self._pdf_view.setDocument(self._pdf_document)
                self._pdf_view.setPageMode(QPdfView.PageMode.MultiPage)
                self._pdf_view.setZoomMode(QPdfView.ZoomMode.FitToWidth)
                self.statusBar().showMessage("Compilation succeeded", 5000)
            else:
                QMessageBox.warning(
                    self,
                    "Preview unavailable",
                    "The PDF was generated but could not be loaded into the preview. It will still be available on disk.",
                )
        else:
            QMessageBox.critical(self, "Compilation failed", "Check the log output for details.")
        self._log_output.append("\n—— Compilation complete ——\n")

    def _open_pdf_externally(self) -> None:
        if not self._build_dir:
            QMessageBox.information(self, "No PDF", "Compile the document first to generate a PDF.")
            return
        pdf_path = self._build_dir / ((self._current_file.stem if self._current_file else "output") + ".pdf")
        if not pdf_path.exists():
            QMessageBox.information(self, "No PDF", "Compile the document first to generate a PDF.")
            return
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(pdf_path))):
            QMessageBox.warning(self, "Open failed", "Could not open the PDF in an external viewer.")

    # region status
    def _update_status(self, *_args) -> None:
        cursor_line = self._editor.textCursor().blockNumber() + 1
        words = len([w for w in self._editor.toPlainText().split() if w])
        self.statusBar().showMessage(f"Line {cursor_line} • Words {words}")

    # endregion status


    # endregion compile

    # region find/replace
    def _find(self, pattern: str, forward: bool, case_sensitive: bool) -> None:
        if not pattern:
            return
        flags = QTextDocument.FindFlags()
        if not forward:
            flags |= QTextDocument.FindBackward
        if case_sensitive:
            flags |= QTextDocument.FindCaseSensitively
        if not self._editor.find(pattern, flags):
            self.statusBar().showMessage("No further matches")

    def _replace_once(self, pattern: str, replacement: str, case_sensitive: bool) -> None:
        if not pattern:
            return
        cursor = self._editor.textCursor()
        selected = cursor.selectedText()
        comparison = selected if case_sensitive else selected.lower()
        target = pattern if case_sensitive else pattern.lower()
        if selected and comparison == target:
            cursor.insertText(replacement)
        self._find(pattern, forward=True, case_sensitive=case_sensitive)

    def _replace_all(self, pattern: str, replacement: str, case_sensitive: bool) -> None:
        if not pattern:
            return
        cursor = self._editor.textCursor()
        cursor.beginEditBlock()
        doc = self._editor.document()
        flags = QTextDocument.FindCaseSensitively if case_sensitive else QTextDocument.FindFlags()
        match_cursor = doc.find(pattern, 0, flags)
        count = 0
        while match_cursor and match_cursor.hasSelection():
            match_cursor.insertText(replacement)
            count += 1
            match_cursor = doc.find(pattern, match_cursor.position(), flags)
        cursor.endEditBlock()
        self.statusBar().showMessage(f"Replaced {count} occurrences", 4000)

    # endregion find/replace

    # region preferences & compiler setup
    def _show_appearance_dialog(self) -> None:
        previous_theme = self._active_theme
        dialog = AppearanceDialog(self._active_theme, self._syntax_colors, self)
        dialog.theme_changed.connect(lambda theme: self._apply_theme(theme, preview=True))
        if dialog.exec() != AppearanceDialog.Accepted:
            if previous_theme != self._active_theme:
                self._apply_theme(previous_theme, preview=True)
            return
        new_theme = dialog.selected_theme()
        new_colors = dialog.selected_colors()
        normalized = {
            key: new_colors.get(key, DEFAULT_HIGHLIGHT_COLORS[key])
            for key in DEFAULT_HIGHLIGHT_COLORS
        }
        self._syntax_colors = normalized
        self._editor.set_syntax_colors(normalized)
        self._settings.set_syntax_colors(normalized)
        self._apply_theme(new_theme)

    def _refresh_editor_palette(self) -> None:
        self._update_action_icons()
        self._editor.viewport().update()
        self._editor.line_number_area().update()
        self._log_output.viewport().update()
        error_line = self._editor.current_error_line()
        self._editor.set_error_highlight(error_line)

    def _update_action_icons(self) -> None:
        size = self.style().pixelMetric(QStyle.PM_ToolBarIconSize, None, self)
        if size <= 0:
            size = 24
        palette = self.palette()
        accent = palette.color(QPalette.Highlight)
        text_color = palette.color(QPalette.ButtonText)
        base_color = palette.color(QPalette.Base)
        self._compile_action.setIcon(self._create_play_icon(size, accent, text_color))
        self._stop_compile_action.setIcon(self._create_stop_icon(size, accent, text_color))
        self._export_pdf_action.setIcon(self._create_pdf_icon(size, accent, text_color, base_color))

    def _create_play_icon(self, size: int, accent: QColor, pen_color: QColor) -> QIcon:
        pix = QPixmap(size, size)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        path = QPainterPath()
        path.moveTo(size * 0.32, size * 0.24)
        path.lineTo(size * 0.72, size * 0.5)
        path.lineTo(size * 0.32, size * 0.76)
        path.closeSubpath()
        painter.fillPath(path, accent)
        pen = QPen(pen_color, max(1, size // 12))
        pen.setJoinStyle(Qt.RoundJoin)
        painter.setPen(pen)
        painter.drawPath(path)
        painter.end()
        return QIcon(pix)

    def _create_stop_icon(self, size: int, accent: QColor, pen_color: QColor) -> QIcon:
        pix = QPixmap(size, size)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(size * 0.28, size * 0.28, size * 0.44, size * 0.44)
        painter.fillRect(rect, accent)
        pen = QPen(pen_color, max(1, size // 14))
        painter.setPen(pen)
        painter.drawRoundedRect(rect, size * 0.08, size * 0.08)
        painter.end()
        return QIcon(pix)

    def _create_pdf_icon(self, size: int, accent: QColor, pen_color: QColor, base_color: QColor) -> QIcon:
        pix = QPixmap(size, size)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing, True)

        page_rect = QRectF(size * 0.2, size * 0.16, size * 0.6, size * 0.68)
        pen = QPen(pen_color, max(1, size // 16))
        painter.setPen(pen)
        page_fill = QColor(base_color)
        if page_fill.lightness() < 150:
            page_fill = page_fill.lighter(140)
        else:
            page_fill = page_fill.darker(105)
        painter.setBrush(page_fill)
        painter.drawRoundedRect(page_rect, size * 0.08, size * 0.08)

        fold_path = QPainterPath()
        fold_path.moveTo(page_rect.right(), page_rect.top() + size * 0.22)
        fold_path.lineTo(page_rect.right() - size * 0.18, page_rect.top())
        fold_path.lineTo(page_rect.right() - size * 0.18, page_rect.top() + size * 0.22)
        fold_path.closeSubpath()
        painter.fillPath(fold_path, accent)
        painter.drawPath(fold_path)

        band_rect = QRectF(page_rect.left() + size * 0.08, page_rect.top() + size * 0.45, page_rect.width() - size * 0.16, size * 0.14)
        painter.fillRect(band_rect, accent)
        painter.end()
        return QIcon(pix)

    def _apply_theme(self, theme: str, preview: bool = False) -> None:
        app = QApplication.instance()
        if app:
            applied = apply_theme(app, theme)
        else:
            applied = theme
        self._active_theme = applied
        if not preview:
            self._settings.set_theme(applied)
        self._refresh_editor_palette()

    def _apply_preferred_compiler(self) -> None:
        stored = self._settings.preferred_compiler()
        if not stored:
            return
        executable = str(stored.get("executable", ""))
        if not executable:
            return
        arguments = stored.get("arguments")
        if not isinstance(arguments, list) or not all(isinstance(arg, str) for arg in arguments):
            candidate = candidate_from_executable(executable, str(stored.get("label") or Path(executable).name))
        else:
            label = str(stored.get("label") or Path(executable).name)
            candidate = CompilerCandidate(executable=executable, arguments=list(arguments), label=label)
        if self._executable_available(candidate.executable):
            self._compiler.set_candidate(candidate)

    def _ensure_compiler_ready(self) -> None:
        if self._compiler_available():
            return
        detected = [c for c in available_compilers() if self._executable_available(c.executable)]
        if detected:
            self._set_compiler(detected[0], persist=True)
            return
        while not self._compiler_available():
            choice = self._prompt_missing_compiler()
            if choice == "download":
                if self._attempt_download_compiler():
                    break
            elif choice == "locate":
                if self._prompt_locate_compiler():
                    break
            else:
                self.close()
                break

    def _compiler_available(self) -> bool:
        candidate = self._compiler.candidate()
        return self._executable_available(candidate.executable)

    def _executable_available(self, executable: str) -> bool:
        path = Path(executable)
        if path.exists():
            if not path.is_file():
                return False
            if os.name == "nt":
                return True
            return os.access(path, os.X_OK)
        return shutil.which(executable) is not None

    def _prompt_missing_compiler(self) -> str:
        dialog = QMessageBox(self)
        dialog.setWindowTitle("Compiler Required")
        dialog.setIcon(QMessageBox.Warning)
        dialog.setText(
            "Aurora could not find a LaTeX compiler. "
            "You can download Tectonic automatically or point to an existing installation."
        )
        download_btn = dialog.addButton("Download Tectonic", QMessageBox.AcceptRole)
        locate_btn = dialog.addButton("Locate Compiler…", QMessageBox.ActionRole)
        dialog.addButton("Quit", QMessageBox.RejectRole)
        dialog.setDefaultButton(download_btn)
        dialog.exec()
        clicked = dialog.clickedButton()
        if clicked == download_btn:
            return "download"
        if clicked == locate_btn:
            return "locate"
        return "quit"

    def _attempt_download_compiler(self) -> bool:
        storage_dir = Path.home() / ".aurora_latex" / "compilers"
        progress = QProgressDialog("Downloading Tectonic…", "Cancel", 0, 100, self)
        progress.setWindowTitle("Fetching Compiler")
        progress.setWindowModality(Qt.WindowModal)
        progress.setMinimumDuration(0)
        progress.setValue(0)

        def update(percent: int) -> None:
            if progress.wasCanceled():
                raise DownloadCancelled()
            progress.setValue(max(0, min(100, percent)))
            QApplication.processEvents()

        try:
            executable = download_tectonic(storage_dir, update)
        except DownloadCancelled:
            progress.close()
            QMessageBox.information(self, "Download cancelled", "The download was cancelled.")
            return False
        except DownloadError as exc:
            progress.close()
            QMessageBox.critical(self, "Download failed", str(exc))
            return False
        except Exception as exc:  # pragma: no cover - unexpected failure guard
            progress.close()
            QMessageBox.critical(self, "Download failed", f"Unexpected error: {exc}")
            return False
        else:
            progress.setValue(100)
            progress.close()
            candidate = candidate_from_executable(str(executable), "Tectonic (bundled)")
            self._set_compiler(candidate, persist=True)
            QMessageBox.information(
                self,
                "Compiler ready",
                "Tectonic was downloaded and configured for this project.",
            )
            return True

    def _prompt_locate_compiler(self) -> bool:
        start_dir = str(self._settings.last_directory())
        path_str, _ = QFileDialog.getOpenFileName(
            self,
            "Locate LaTeX compiler",
            start_dir,
            "Executables (*)",
        )
        if not path_str:
            return False
        path = Path(path_str)
        if not path.exists() or not path.is_file():
            QMessageBox.critical(self, "Invalid selection", "Please choose a valid compiler executable.")
            return False
        if os.name != "nt" and not os.access(path, os.X_OK):
            QMessageBox.critical(self, "Not executable", "The selected file is not executable.")
            return False
        candidate = candidate_from_executable(str(path), f"Custom ({path.name})")
        self._set_compiler(candidate, persist=True)
        self._settings.set_last_directory(path.parent)
        self.statusBar().showMessage(f"Compiler set to {candidate.label}", 5000)
        return True

    def _set_compiler(self, candidate: CompilerCandidate, persist: bool = True) -> None:
        self._compiler.set_candidate(candidate)
        if persist:
            self._settings.set_preferred_compiler(candidate)

    def _show_preferences(self) -> None:
        available = list(available_compilers())
        current = self._compiler.candidate()
        if all(c.executable != current.executable for c in available):
            available.append(current)
        dialog = CompilerSettingsDialog(available, current, self)
        if dialog.exec() == CompilerSettingsDialog.Accepted:
            chosen = dialog.selected_compiler()
            if not chosen:
                return
            self._set_compiler(chosen, persist=True)
            if not self._compiler_available():
                QMessageBox.warning(
                    self,
                    "Compiler not available",
                    "Aurora could not verify the selected compiler. Compilation may fail until it is installed.",
                )
                self._ensure_compiler_ready()
            else:
                self.statusBar().showMessage(f"Compiler set to {chosen.label}", 5000)

    # endregion preferences & compiler setup


    def closeEvent(self, event: QCloseEvent) -> None:  # type: ignore[override]
        if self._confirm_discard_changes():
            event.accept()
        else:
            event.ignore()
