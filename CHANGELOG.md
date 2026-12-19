# Changelog
All notable changes to this project will be documented in this file.
This project does not strictly follow Semantic Versioning. Dates and tags are used to track releases and builds.

## Unreleased

## 2026-12-18 - V0.7.0
### Added
- Password protection UI (login password + security question) with full localization, and `password`/`history` localization keys completed across all 7 language files.
- Folder tree keyboard navigation (Up/Down) now keeps the right-hand card grid in sync, with programmatic-selection suppression and duplicate-path deduplication.
- Test coverage and regression updates for import/export robustness, layout checks, and password/settings integration.

### Changed
- Version bumped to **V0.7.0**; About dialog content and date refreshed.
- Toolbar: custom single-row layout with `>>` overflow menu for actions, search box and language selector; labels with two CJK characters (including Search) are widened by 5px without changing the overall layout, and widths are recalculated after language switching.
- Toolbar layout tuning: action buttons explicitly keep 32px icons in the custom container, the language selector uses a fixed 76px width, and the search input adapts its width to the available space.
- Import/export: more robust handling of malformed/large bookmark HTML; data files are saved after import/undo; atomic compact JSON writes.
- UI stability: reduced heavy import logging, debounced/cached status bar statistics, and improved large card-grid display.
- `build.py`: uses script-directory absolute paths, runs `sys.executable -m PyInstaller`, checks PyInstaller exit code, and removes the unused duplicate `resource_path`.
- Removed unused `Config.export_to_json` / `Config.import_from_json` and the unused `json` import.
- Updated README, README_zh, CONTRIBUTING, SECURITY, issue/PR templates and build instructions to match the current repository and dependencies.

### Security
- Favicon/title network fetching hardened: rejects localhost and private/loopback/link-local/reserved IPs (including DNS resolution checks), re-validates every redirect and limits redirect hops, streams responses with 2 MB page/icon limits, and closes responses reliably; network fetching stays disabled by default.
- Unified URL validation before opening links from blind box and history.

### Fixed
- Malformed bookmark HTML no longer causes repeated nested-folder import loops.
- `>>` overflow menu opens correctly and keeps search/language controls accessible (including in Japanese UI).
- Stale tests updated (`SettingsDialog` requires an `app` argument; toolbar spacing assertion matches the current implementation).
- Toolbar action icons no longer fall back to smaller default icons after switching to the custom single-row container; the search box adapts to available width again and is visible in the default 1200px Chinese layout.
- Windowed/frozen EXE no longer emits `OSError: [Errno 9] Bad file descriptor` logging errors on startup: `setup_logging()` adds `StreamHandler` only when stderr is valid and keeps `RotatingFileHandler` in no-console mode.

## 2026-04-01
### Added
- HTML import regression coverage for malformed/real-world bookmark structures (multiline tags, mixed-case tags, partial closing, large inputs).
- Export→import consistency checks for special characters and HTML escaping.

### Changed
- UI: unified light theme (Windows 11–style), improved consistency across toolbar, dialogs, lists, and tree view.
- UI: toolbar spacing/padding and search area layout adjustments.

### Fixed
- Security hardening: unified URL validation before opening links from blind box and history.
- Performance: reduced heavy import logging (large content/structures downgraded to debug).
- Performance: debounced and cached status bar statistics to reduce UI stalls on large datasets.
- Reliability: internal data save uses compact JSON and atomic write (write temp then replace).
