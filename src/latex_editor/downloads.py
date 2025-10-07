from __future__ import annotations

import platform
import shutil
import tarfile
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional
from urllib import request


class DownloadError(RuntimeError):
    """Raised when a download or installation step fails."""


class DownloadCancelled(RuntimeError):
    """Raised when the user cancels a download in progress."""


@dataclass
class ReleaseInfo:
    url: str
    archive_type: str  # "tar" or "zip"
    description: str


def download_tectonic(target_root: Path, progress_cb: Optional[Callable[[int], None]] = None) -> Path:
    """Download and extract the Tectonic compiler into ``target_root``.

    Returns the path to the executable.
    """

    info = _tectonic_release_info()
    target_root.mkdir(parents=True, exist_ok=True)
    archive_path = target_root / "tectonic_download"

    try:
        _stream_download(info.url, archive_path, progress_cb)
    except DownloadCancelled:
        if archive_path.exists():
            archive_path.unlink()
        raise
    except Exception as exc:  # pragma: no cover - defensive
        if archive_path.exists():
            archive_path.unlink()
        raise DownloadError(f"Failed to download Tectonic: {exc}") from exc

    install_dir = target_root / "tectonic"
    if install_dir.exists():
        if install_dir.is_dir():
            shutil.rmtree(install_dir)
        else:
            install_dir.unlink()
    install_dir.mkdir(parents=True, exist_ok=True)

    try:
        if info.archive_type == "tar":
            with tarfile.open(archive_path, "r:gz") as tar:
                tar.extractall(path=install_dir)
        elif info.archive_type == "zip":
            with zipfile.ZipFile(archive_path, "r") as zf:
                zf.extractall(path=install_dir)
        else:  # pragma: no cover - unsupported type safeguard
            raise DownloadError(f"Unsupported archive type: {info.archive_type}")
    except Exception as exc:  # pragma: no cover - defensive
        raise DownloadError(f"Failed to unpack Tectonic archive: {exc}") from exc
    finally:
        archive_path.unlink(missing_ok=True)

    executable = _locate_executable(install_dir)
    if executable is None:
        raise DownloadError("Could not locate the Tectonic binary inside the archive.")

    _make_executable(executable)
    return executable


def _stream_download(url: str, destination: Path, progress_cb: Optional[Callable[[int], None]]) -> None:
    with request.urlopen(url) as response, destination.open("wb") as handle:
        total = response.headers.get("Content-Length")
        total_bytes = int(total) if total and total.isdigit() else 0
        downloaded = 0
        chunk_size = 1024 * 128
        while True:
            chunk = response.read(chunk_size)
            if not chunk:
                break
            handle.write(chunk)
            downloaded += len(chunk)
            if progress_cb:
                percent = int(downloaded * 100 / total_bytes) if total_bytes else 0
                progress_cb(percent)
        if progress_cb:
            progress_cb(100)


def _tectonic_release_info() -> ReleaseInfo:
    system = platform.system().lower()
    machine = platform.machine().lower()

    base = "https://github.com/tectonic-typesetting/tectonic/releases/latest/download"

    if system == "darwin":
        if machine in {"arm64", "aarch64"}:
            filename = "tectonic-aarch64-apple-darwin.tar.gz"
        else:
            filename = "tectonic-x86_64-apple-darwin.tar.gz"
        archive_type = "tar"
    elif system == "linux":
        if machine in {"arm64", "aarch64"}:
            filename = "tectonic-aarch64-unknown-linux-gnu.tar.gz"
        else:
            filename = "tectonic-x86_64-unknown-linux-gnu.tar.gz"
        archive_type = "tar"
    elif system == "windows":
        filename = "tectonic-x86_64-pc-windows-msvc.zip"
        archive_type = "zip"
    else:  # pragma: no cover - unusual platforms
        raise DownloadError(f"Unsupported platform: {system}")

    url = f"{base}/{filename}"
    return ReleaseInfo(url=url, archive_type=archive_type, description="Tectonic compiler")


def _locate_executable(directory: Path) -> Optional[Path]:
    candidates: list[Path] = []
    for path in directory.rglob("tectonic*"):
        if path.is_file():
            candidates.append(path)
    if not candidates:
        return None
    # Prefer binaries without extensions on Unix, with .exe on Windows
    system = platform.system().lower()
    if system == "windows":
        executables = [c for c in candidates if c.suffix.lower() == ".exe"]
        return executables[0] if executables else candidates[0]
    return candidates[0]


def _make_executable(path: Path) -> None:
    try:
        mode = path.stat().st_mode
        path.chmod(mode | 0o111)
    except PermissionError:  # pragma: no cover - best effort on Windows
        pass

