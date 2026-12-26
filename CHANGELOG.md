# Changelog

All notable changes to this project are documented here.
This project follows [Semantic Versioning](https://semver.org).

## [Unreleased]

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
