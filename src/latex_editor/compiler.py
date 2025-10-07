from __future__ import annotations

import shutil
from dataclasses import dataclass
import os
from pathlib import Path
from typing import Iterable, Optional

from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, Signal


@dataclass
class CompilationResult:
    success: bool
    pdf_path: Optional[Path]
    log: str
    error_line: Optional[int]


@dataclass
class CompilerCandidate:
    executable: str
    arguments: list[str]
    label: str


DEFAULT_CANDIDATES = [
    CompilerCandidate("latexmk", ["-pdf", "-interaction=nonstopmode", "-synctex=1"], "latexmk (pdf)"),
    CompilerCandidate("tectonic", ["-X", "compile", "--keep-logs", "--keep-intermediates"], "tectonic"),
    CompilerCandidate("pdflatex", ["-interaction=nonstopmode", "-synctex=1"], "pdflatex"),
]


class LatexCompiler(QObject):
    """Runs LaTeX compilation in a background process."""

    log_chunk = Signal(str)
    finished = Signal(object)  # emits CompilationResult
    started = Signal(Path)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._process = QProcess(self)
        self._process.setProcessChannelMode(QProcess.MergedChannels)
        self._process.readyReadStandardOutput.connect(self._handle_stdout)
        self._process.finished.connect(self._handle_finished)
        self._process.errorOccurred.connect(self._handle_error)
        self._current_pdf: Optional[Path] = None
        self._log_parts: list[str] = []
        self._error_line: Optional[int] = None
        self._candidate = pick_default_compiler()

    def set_candidate(self, candidate: CompilerCandidate) -> None:
        self._candidate = candidate

    def candidate(self) -> CompilerCandidate:
        return self._candidate

    def compile(self, tex_file: Path, output_dir: Path) -> None:
        if self._process.state() != QProcess.NotRunning:
            self._process.kill()
            self._process.waitForFinished(3000)
        output_dir.mkdir(parents=True, exist_ok=True)
        self._log_parts.clear()
        self._error_line = None
        self._current_pdf = output_dir / (tex_file.stem + ".pdf")
        arguments = list(self._candidate.arguments)
        exe_name = Path(self._candidate.executable).name.lower()
        if exe_name == "latexmk":
            arguments.extend([f"-outdir={output_dir}", str(tex_file)])
        elif exe_name == "tectonic":
            arguments.extend(["--outdir", str(output_dir), str(tex_file)])
        else:
            arguments.extend(["-output-directory", str(output_dir), str(tex_file)])
        self._process.setWorkingDirectory(str(tex_file.parent))
        self._process.setProgram(self._candidate.executable)
        env = QProcessEnvironment.systemEnvironment()
        candidate_path = Path(self._candidate.executable)
        path_value = env.value("PATH", "")
        path_parts = [p for p in path_value.split(os.pathsep) if p]
        if candidate_path.is_absolute():
            candidate_dir = str(candidate_path.parent)
            if candidate_dir not in path_parts:
                path_parts.insert(0, candidate_dir)
        env.insert("PATH", os.pathsep.join(path_parts))
        self._process.setProcessEnvironment(env)
        self._process.start(self._candidate.executable, arguments)
        self.started.emit(tex_file)

    def stop(self) -> None:
        if self._process.state() != QProcess.NotRunning:
            self._process.terminate()
            if not self._process.waitForFinished(2000):
                self._process.kill()

    def _handle_stdout(self) -> None:
        text = self._process.readAllStandardOutput().data().decode("utf-8", errors="replace")
        if text:
            self._log_parts.append(text)
            self.log_chunk.emit(text)
            line = parse_error_line(text)
            if line is not None:
                self._error_line = line

    def _handle_finished(self, exit_code: int, _exit_status) -> None:  # type: ignore[override]
        log_text = "".join(self._log_parts)
        success = exit_code == 0 and (self._current_pdf and self._current_pdf.exists())
        pdf_path = self._current_pdf if success else None
        result = CompilationResult(
            success=bool(success),
            pdf_path=pdf_path,
            log=log_text,
            error_line=self._error_line,
        )
        self.finished.emit(result)

    def _handle_error(self, error: QProcess.ProcessError) -> None:
        message = f"\n[compiler] Error: {error.name} ({error.value})\n"
        self._log_parts.append(message)
        self.log_chunk.emit(message)


def parse_error_line(log_chunk: str) -> Optional[int]:
    for line in log_chunk.splitlines():
        if line.startswith("!"):
            continue
        if "l." in line:
            try:
                marker = line.split("l.")[1]
                digits = ""
                for char in marker:
                    if char.isdigit():
                        digits += char
                    else:
                        break
                if digits:
                    return int(digits)
            except (ValueError, IndexError):
                continue
    return None


def pick_default_compiler(candidates: Iterable[CompilerCandidate] = DEFAULT_CANDIDATES) -> CompilerCandidate:
    for candidate in candidates:
        if shutil.which(candidate.executable):
            return candidate
    return DEFAULT_CANDIDATES[-1]


def available_compilers(candidates: Iterable[CompilerCandidate] = DEFAULT_CANDIDATES) -> list[CompilerCandidate]:
    found = [candidate for candidate in candidates if shutil.which(candidate.executable)]
    return found or list(DEFAULT_CANDIDATES)


def candidate_from_executable(executable: str, label: Optional[str] = None) -> CompilerCandidate:
    """Guess reasonable arguments for a given compiler path."""

    path = Path(executable)
    name = path.name.lower()
    if label is None:
        label = path.name if path.suffix else path.name or executable
    if "latexmk" in name:
        args = ["-pdf", "-interaction=nonstopmode", "-synctex=1"]
    elif "tectonic" in name:
        args = ["-X", "compile", "--keep-logs", "--keep-intermediates"]
    else:
        args = ["-interaction=nonstopmode", "-synctex=1"]
    return CompilerCandidate(executable=str(path), arguments=args, label=label)
