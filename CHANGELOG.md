# Changelog

All notable changes to this project are documented here.
This project follows [Semantic Versioning](https://semver.org).

## [Unreleased]

## [0.6.0] - 2026-12-29

### Changed
- The project is now shown as "Photosorter" in the launcher.
- The dashboard log styles lines by kind (warning, error, success, summary, progress and others) and highlights paths, folder and file names, numbers, sizes and times inside them.
- Screenshot grouping logs which event folder is opening, out of how many and how many are left, as the last line before each grouper window.

## [0.5.0] - 2026-12-28

### Changed
- `_photosorter_ui.bat` and `main.py --ui` show the dashboard in its own window by default; `--browser` opens it in the browser as before.
- `.project_config.yml` follows config standard v4 (`run_command` says what runs).

## [0.4.0] - 2026-12-26

### Added
- The dashboard in its own window (pywebview) instead of a browser tab: `_photosorter_window.bat`, or `--ui --window`. It remembers its size and place, asks before closing during a run, and falls back to the browser when no native window can be shown.

### Fixed
- "Stop server" no longer hangs while an idle dashboard page is connected.

## [0.3.1] - 2026-12-26

### Fixed
- The ExifTool stage no longer crawls when another program fills the CPU: ExifTool runs at Above Normal priority instead of inheriting a lowered one from the console (also in the legacy CLI).
- ExifTool is started again, up to three times, when it cannot load its own Perl files (`Permission denied`, a file briefly locked).

### Changed
- The ExifTool stage counts sidecars as they are written, and logs a warning when none has appeared for 30 seconds.

## [0.3.0] - 2026-12-26

### Removed
- Dashboard buttons **Resume** (it never restarted a paused run) and **Restart** (**Run** already resets before it starts). The REST endpoints stay (PS-16).

## [0.2.0] - 2026-12-26

### Changed
- Launching the dashboard (`_photosorter_ui.bat`, `main.py --ui`) starts the pipeline at once instead of waiting for **Run**. Set `dashboard.auto_run` to `false` in `config.json` to wait for the button (PS-15).

## [0.1.1] - 2026-12-20

### Removed
- Project copies of the OpenSpec skills and `/opsx` commands for Claude Code (`.claude/skills`, `.claude/commands/opsx`) and Codex (`.codex/skills`); they were identical to the user-wide copies in `~/.agents/skills` and `~/.claude/commands/opsx`.

### Added
- Regression test for PS-11: a camera-named sidecar (`DSC04465.JPG._exif`) with no subject anywhere is reported by step 7 and parked in `__ORPHANS` by step 8.

### Security
- Dev tooling (`.opencode`): upgrade `@opencode-ai/plugin` to 1.19.6 and override `cross-spawn` (7.1.2), `effect` (4.0.0-beta.107) and `zod` (4.6.7) to clear the open Dependabot alerts; `toml` is no longer in the tree.
