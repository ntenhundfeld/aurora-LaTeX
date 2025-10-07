# Aurora LaTeX Editor

Aurora is an offline-first, desktop-friendly LaTeX editor that pairs a modern writing experience with an integrated compiler and PDF preview. It is designed for people who want the convenience of an IDE-style editor without relying on online services like Overleaf.

## Features

- Split-pane workspace with a responsive LaTeX editor, live PDF preview, and build log console
- Syntax highlighting, line numbers, auto-indentation, and find/replace utilities
- Template gallery to bootstrap common document types (article, report, beamer)
- One-click compilation with support for `latexmk`, `tectonic`, or `pdflatex`
- Guided setup that checks for a compiler at launch and can download Tectonic for you
- Context-aware command suggestions (e.g. auto-closing environments) triggered as you type
- Appearance controls with light/dark themes and customizable syntax colours
- Built-in project browser to manage supporting assets (images, `.bib` files, etc.)
- Optional editor word wrap toggle for comfortable drafting on smaller screens
- Error line detection with direct navigation/highlighting inside the editor
- Dark, low-glare interface tailored for long writing sessions
- Remembers last open directory and compiler preference between runs

## Prerequisites

- Python 3.10 or newer
- A LaTeX distribution installed locally (e.g. TeX Live, MacTeX, MiKTeX)
- One of the supported compilers available on your `PATH` (`latexmk`, `tectonic`, or `pdflatex`)
  - If none are installed, Aurora can download a self-contained Tectonic binary the first time you run it (requires an internet connection for the download only).

## Installation

```bash
python -m venv .venv
source .venv/bin/activate  # On Windows use: .venv\Scripts\activate
pip install -r requirements.txt
```

## Usage

```bash
python src/main.py
```

- Use **File → New** to create a document from a curated template.
- Save your work (`Ctrl+S`) and press `Ctrl+Shift+B` (or the *Compile* button) to produce a PDF.
- The build log appears underneath the editor. Error lines are highlighted for quick fixing.
- **View → Zoom** controls adjust the PDF preview, and **File → Open PDF** launches your system viewer.
- Configure the compiler under **File → Compiler Preferences…** if you installed a specific toolchain.
- Switch between dark/light palettes or tweak syntax colours via **View → Appearance…**.

## Project Structure

```
├── README.md
├── requirements.txt
└── src
    ├── main.py
    └── latex_editor
        ├── __init__.py
        ├── app.py
        ├── compiler.py
        ├── dialogs.py
        ├── editor_widget.py
        ├── find_widget.py
        ├── main_window.py
        ├── settings.py
        └── templates.py
```

## Notes

- Aurora stores lightweight user preferences via Qt's settings system (per-platform locations).
- The preview pane relies on Qt's PDF module. If you encounter rendering issues, ensure `PySide6` is fully installed for your platform.
- Logs and auxiliary compilation files are written to a `build/` folder alongside your `.tex` source.
