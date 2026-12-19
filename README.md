# URLNav (URL Navigator)

[![Version](https://img.shields.io/badge/version-V0.7.0-blue.svg)](CHANGELOG.md)
[![License](https://img.shields.io/badge/license-Custom-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.8%2B-blue.svg)](https://python.org)
[![PyQt5](https://img.shields.io/badge/PyQt5-5.15%2B-green.svg)](https://pypi.org/project/PyQt5/)

URLNav is a Windows-first desktop bookmark manager built with PyQt5. It focuses on fast organization, import/export compatibility, and practical safety checks.

[中文说明](README_zh.md) | [User Guide](docs/user_guide.md) | [用户指南](docs/用户指南.md)

Current version: **V0.7.0** — see [CHANGELOG.md](CHANGELOG.md) for details. Repository: <https://github.com/yihufree/URL-Navigator>.

## Features

- Folder hierarchy for bookmarks, with folder-tree keyboard navigation that keeps the card grid in sync
- Full-text search
- Import/Export: Netscape bookmarks HTML and JSON (compatible with common browsers)
- Favicon fetching & caching (network fetch is disabled by default and can be enabled in Settings; when enabled it only accesses public hosts and limits redirects and response size)
- "Blind box" random browsing within a selected folder
- History tracking
- Edit lock mode (prevent accidental changes) and optional password protection (password + security question)
- Card multi-selection, cut/copy/paste, drag-and-drop, sorting and undo
- Auto backup
- Multi-language UI (7 languages: 中文, English, 日本語, 한국어, Deutsch, Français, Español; see `languages/`)

## Screenshot

![Main Interface](docs/images/screenshot.png)

## Install & Run

### Requirements

- Python 3.8+
- Windows (macOS/Linux are not actively tested)

### From source

```bash
git clone https://github.com/yihufree/URL-Navigator.git
cd URL-Navigator
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

### Optional dependencies

Optional packages are already listed in `requirements.txt`:

- `lxml` and `lxml_html_clean`: safer/faster HTML parsing and cleaning fallback

## Tests (Regression)

This repo uses lightweight regression scripts (no pytest required). Run them from the repository root:

```bash
python tests/test_import_html_regression.py
python tests/test_final_multilanguage.py
python tests/fix_verification.py
python tests/test_layout_optimization.py
python tests/test_password_integration.py
```

On headless environments, set `QT_QPA_PLATFORM=offscreen`. Some other scripts under `tests/` are manual/UI checks; inspect them before running.

## Build (Single EXE)

Install PyInstaller first, then run the build script with the same Python interpreter:

```bash
pip install pyinstaller
python build.py
```

The output executable is generated under `dist/` (for example `dist/URLNav_YYYYMMDD.exe`).

## Security

- Please report security issues privately. See [SECURITY.md](SECURITY.md).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

This project uses a custom, non-commercial license. See [LICENSE](LICENSE).
