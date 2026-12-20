# Changelog

All notable changes to this project are documented here.
This project follows [Semantic Versioning](https://semver.org).

## [Unreleased]

### Removed
- Project copies of the OpenSpec skills and `/opsx` commands for Claude Code (`.claude/skills`, `.claude/commands/opsx`) and Codex (`.codex/skills`); they were identical to the user-wide copies in `~/.agents/skills` and `~/.claude/commands/opsx`.

### Added
- Regression test for PS-11: a camera-named sidecar (`DSC04465.JPG._exif`) with no subject anywhere is reported by step 7 and parked in `__ORPHANS` by step 8.
