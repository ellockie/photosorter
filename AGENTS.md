# PROJECT KNOWLEDGE BASE

**Generated:** 2026-05-23
**Commit:** ba189bd
**Branch:** master

## READ FIRST — THE ARCHIVE STANDARD

**`ARCHIVE_STANDARD.md` (repo root) defines the target shape of the photo + video
archive on disk.** Before writing or changing any code that creates, moves, renames
or scans archive folders, read its **Terms and Rule index** (the first ~80 lines),
then **the section you are about to touch** — not the whole file. It comes in four
parts:

| File | Holds | Read it when |
| --- | --- | --- |
| `ARCHIVE_STANDARD.md` | The rules, by ID | Always: the index, then your section |
| `archive_standard.yaml` | §8: every regex, marker, folder name and extension, machine-readable | You need an exact pattern or list; `tests/test_standard_yaml_matches_code.py` holds it to the code |
| `docs/ARCHIVE_STANDARD_STATUS.md` | What is implemented, where, and which test covers it | Before assuming a rule is enforced |
| `docs/ARCHIVE_STANDARD_RATIONALE.md` | Why a rule is the way it is; amendment history | Before proposing to change a rule |

The standard defines:

- the path `ROOT/<YYYY>/<NN>. <Month>/<dated folder>/…` and what may sit at each level
- the dated-folder and media-file naming grammars, and the historical forms still read
- `___GROUP___[ <description> ]` marking, and the `___` date-time span that closes
  the name, on any dated folder holding dated children (§3; step 6 of
  `tools/restructure_archive.py` maintains both, and converts every earlier
  spelling it meets)
- the **closed** set of `__`-prefixed subfolders allowed inside a dated folder
- sidecar naming and pairing
- **one definition per rule** (T8) — taxonomy, regexes and constants each live in
  exactly one module. Never restate one in a stage.

Rules carry stable IDs (`P1`, `N3`, `C2`, `S1`, `F5`, `X4`, `T2`); cite the ID.
`archive_standard.yaml` is the machine-readable form — parse that, not the prose.
A change to a rule changes the standard, the YAML, the status and the rationale
together, and bumps the version in both the standard's first line and the YAML.

It is **settled** (v1.8 at the time of writing; the version is in its first
line and in the YAML) — every rule is decided — and it is also written to be handed
to third-party tools, so it describes the target, not necessarily the current
code. What is enforced is whatever the status document says: the
restructure tool maintains groups (§3), parking areas (§4.1), companion
placement and legacy migration (§6, §4.2), and its steps 7 and 8 are the
compliance checker and the prompted fixer (§7, `tools/archive_compliance.py`).
Some rules are still decided but unbuilt (S8, D-rules, parts of M). Settled is
not implemented — do not treat an unenforced rule as licence to "fix" a live
archive in passing.

Open review items against the standard and the repo are tracked in
`docs/ARCHIVE_STANDARD_REVIEW_ACTION_PLAN.md`.

## OVERVIEW

photosorter — Python 3.13 photo processing pipeline: rename, sort, and organise digital photos by EXIF metadata. Uses exiftool for metadata extraction and Poetry for dependency management. Windows-only.

There are **two programs in `src/`**. The **pipeline** (`src/core/`,
`src/pipeline_stages/`, `src/server.py`) is the current one, run with the
dashboard by `_photosorter_ui.bat` (`src/main.py --ui`). The **legacy CLI**
(`src/main.py --cli`, all of `src/legacy_cli/`) is the older sequential `_TASK_*()` script, run by
`_photosorter.bat`; it works in `____TO_SORT` and is kept running, not extended.

## STRUCTURE

```
./
├── src/
│   ├── main.py             # Entry: --ui (pipeline dashboard) or --cli (legacy)
│   ├── core/               # Pipeline core, a package (see below); `from src.core import X` still works
│   ├── server.py           # FastAPI dashboard server (serves src/pipeline/static)
│   ├── pipeline_stages/    # One module per stage, plus the leaf engines they share
│   ├── utils/              # Checksums, dimensions, progress, colour, decorators
│   ├── constants/          # months.py, camera_symbols.py, camera_uploads.py (leaves)
│   └── legacy_cli/         # The legacy CLI: cli.py, common/, constants.py, folder_sorter.py, ...
├── tools/         # Stdlib-only archive maintenance tools (restructure, compliance, clocks, hashes)
├── tests/         # ~40 pytest files, ~920 cases, about two minutes
├── docs/          # NAS archive index design, handovers, the review action plan
├── openspec/      # OpenSpec spec-driven change management
├── .{claude,cursor,gemini,qwen,windsurf,codex,kiro,…}/  # AI harness configs (same openspec skills)
├── _photosorter_ui.bat     # Entry: pipeline + dashboard (own window)
├── _photosorter_window.bat # Entry: the same, window even with open_browser off
├── _photosorter.bat        # Entry: legacy CLI
└── _restructure_archive.bat / .ps1   # Entry: tools/restructure_archive.py
```

## WHERE TO LOOK

| Task | Location | Notes |
|------|----------|-------|
| Pipeline core | `src/core/` | One module per concern, imported in one direction: `models` (states, errors, records) → `config` (`default_config`, `load_config`, `__DONT_MOVE` helpers) → `fileops` (`safe_move`, `safe_rename`, `safe_delete`) → `media` (`MediaAsset`) → `context` (`PipelineContext`) → `pipeline` (`PipelineStage`, `PipelineOrchestrator`) → `safety` (`SafetyValidationStage`) and `collisions` (`NameCollisionResolver`). Everything is re-exported from `src.core`, but **patch a name on the part that owns it**; `tests/conftest.py` guards every part that binds a file primitive, and `tests/test_core_package.py` fails if a part is missed or the layering breaks |
| Dashboard window | `src/native_window.py` | pywebview frame around the served page (`--ui`; `--browser` opts out): icon, remembered place, close question. No UI of its own; the dashboard stays in `src/pipeline/static`. `_serve_in_window` in `src/server.py` ties its life to the server's |
| Stage order | `src/pipeline_stages/default.py` | `build_default_stages` |
| Name grammars (T8) | `src/pipeline_stages/stamps.py`, `grouping_names.py`, `taxonomy.py`, `parking.py` | Leaf modules; the one definition of each grammar |
| Legacy CLI: task sequence | `src/main.py` | Sequential `_TASK_*()` calls (`--cli`) |
| Legacy CLI: EXIF extraction & file rename | `src/legacy_cli/common/common.py` | ~740 lines |
| Legacy CLI: paths & camera symbols | `src/legacy_cli/constants.py` | `PHOTO_BASE_FOLDER` env var required; the three values the pipeline shares are in `src/constants/camera_uploads.py` |
| Legacy CLI: global counters | `src/legacy_cli/common/globals.py` | Mutable module-level state |
| Legacy CLI: folder sorting into year/month | `src/legacy_cli/folder_sorter.py` | `ReadyPhotosFolderMover` class |
| Camera-upload separation | `src/move_other_images.py`, `src/other_image_classifier.py` | Used by the legacy CLI **and** by pipeline stages of the same name |
| Photo selection/copying | `src/legacy_cli/photo_folder_copier.py` | Marker-based selective copy; standalone |
| HDR cluster detection | `src/legacy_cli/sortHDRfiles (cleaner).py` | Python 2 legacy, standalone |
| Archive maintenance tools | `tools/` | Stdlib-only; run on a bare interpreter. `tools/tool_loader.py` is the one definition of how they reach `src` (`load_by_path` for a leaf module, `import_src` for one with project imports) — never write another loader; `tests/test_tool_loader.py` fails if one appears |
| Restructuring an archive | `tools/restructure_archive.py` | The front door, steps 0–8 (re-time, canonicalise, reconcile, group, reconcile, canonicalise, mark groups, check, fix); `_restructure_archive.bat` / `.ps1` at the root |
| The restructure tool's parts | `tools/restructure/` | One module per concern, imported in one direction: `base` (paths, loaded engines) → `console` → `issues` → `targets` → `journal` → the steps (`grouping_step`, `reconcile_step`, `empty_folders`, `canonicalise_step`, `group_markers`, `compliance_step`, `retime_step`) → `runner` (step table, `Run`, command line, `main`). `restructure_archive.py` re-exports every name; a test patching a module-level name must patch it on the part that owns it (`tool.runner.confirm`, `tool.retime_step.TIMEZONE_PATH`) |
| Compliance check and fix (steps 7, 8) | `tools/archive_compliance.py` | Inspection and migration plans; the restructure tool supplies guards, prompts, movers and journal |
| Where the grouper GUI lives | `src/pipeline_stages/grouper_launch.py` | Leaf module: install detection, command line, and the before/after count — files, media, sidecars, bytes — every caller brackets a window with (T9). One definition |
| Two shots in one second | `src/pipeline_stages/siblings.py` | Leaf module: the one definition of F9a/F9b — sub-second evidence, ordinal fallback. Consulted before the collision resolver by both rename and folder sorting, and by restructure step 8 |
| Companion + sidecar matching | `src/pipeline_stages/companion_matching.py` | Leaf module: the engine. `reconcile_folder` (per event folder, capture time), `place_companions` (whole target, gather-then-distribute, name match; X10/X13 + MD5 on collision), `migrate_legacy_containers` (`##   EXIFs   ##`->`__EXIF`), `survey_trees` (read-only: non-compliant folders, legacy containers). Pipeline stage AND restructure tool both run it |
| Motion photos (X16) | `src/pipeline_stages/embedded_videos.py` | Leaf module: finds stills carrying an embedded video (byte sniff, then ExifTool reading the file) and extracts it to `__VIDEOS_EXTRACTED\<still>.MOTION.mp4`. Run by the `embedded-video-extraction` stage (after folder sorting) and by reconciliation pass 7 of `tools/restructure_archive.py`; step 7 reports a missing one as X16. The clip is a companion kind, so matching carries it with its still |
| NAS inbox intake | `src/pipeline_stages/nas_harvest.py` | Copies `paths.ingest.nas_inbox` into the INBOX (MD5-verified), then parks each original under `__HARVESTED\<run>\` on the NAS by a no-replace rename. Never deletes or overwrites on the NAS; a delivery ledger in `.JOURNAL` stops a half-finished run delivering twice. `nas_harvest.enabled` switches it on |
| Hash manifests (M1-M9) | `src/pipeline_stages/hash_manifest.py` + `tools/write_hash_manifests.py` | Leaf engine + stdlib CLI. Dry run stats only; `--apply` hashes, writes `__HASHES/manifest.tsv` via temp file (M6), journals under `__LOGS`. Not yet a pipeline stage or restructure step |
| Camera clocks, trips, time zones | `src/pipeline_stages/timezone_engine.py` + `timezone.json` (repo root) | ARCHIVE_STANDARD §5.3 (K1-K11). One engine: reading + camera clock + trips + calibrations -> local stamp. Intake stage `timezone-and-travel` asks per folder (yes / yes to all / no); restructure **step 0** re-dates sorted folders via `retime_plan.py`. Read-only aids: `tools/clock_evidence_report.py`, `tools/timezone_visualiser.py` (text + HTML), `tools/time_calculator.html` (built by `tools/build_time_calculator.py`; its JS is held to the engine by `tests/fixtures/time_vectors.json`). Countries resolve via tzdata; `python -m src.list_zones` lists them |
| Stage progress + ETA | `src/utils/progress.py` | Leaf module: `StageProgress` — the one definition of how a long stage reports where it is (bar, rate, ETA) to both the dashboard and the log. Built via `context.progress(...)` |
| What a stage is for | `PipelineStage.description` in `src/core/pipeline.py` | One sentence per stage, shown in the dashboard and logged on entry. `tests/test_stage_insights.py` fails if a stage ships without one |
| Where a run's time went | `PipelineOrchestrator._close_run` | Times every stage from a `finally` (so a failed one is timed too) and ranks the slowest five |
| `__DONT_MOVE` exclusion | `dont_move_folder_name` / `protected_intake_folders` / `is_protected` in `src/core/config.py` | One definition (T8); `provenance.dont_move_folder` delegates here. Excluded from BOTH the input snapshot and the safety output scan — excluding it from one side only lets a file parked there satisfy a lost input's checksum. Watched instead by `measure_folder` (stat only, never its content) |
| Media arriving mid-run | `PipelineContext.extend_snapshot` in `src/core/context.py` | Merges into the safety snapshot (`snapshot_inputs` REPLACES it). Called by `upload-harvest` and `legacy-unsorted-migration` after a move succeeds, with only what actually landed — a file left behind by a collision prompt is still in Camera Uploads, which is not an output root |
| Tests | `tests/` | Pytest; one file per engine or tool (`test_restructure_*.py` — one per module of `tools/restructure/`, sharing `tests/restructure_support.py` — `test_archive_compliance.py`, `test_pipeline_core.py`, …). `test_t8_single_definition.py` and `test_taxonomy_single_source.py` hold T8 |

## ISSUE TRACKING

GitHub issues are referenced with a `PS-<issue number>` prefix (e.g. `PS-2` =
[issue #2](https://github.com/ellockie/photosorter/issues/2)). Issue titles
carry the prefix themselves (`PS-2 docs: finish ARCHIVE_STANDARD.md draft`) and
use a conventional-commit-style `type: summary` after it. Reference the
relevant `PS-<n>` in commit messages for work tied to an open issue, e.g.:

```text
docs: settle ARCHIVE_STANDARD.md S4 subfolder set (PS-2)
```

## CONVENTIONS — PIPELINE AND TOOLS

- One definition per rule (T8): import a grammar, marker or folder name from its leaf module; never restate it
- Leaf modules import nothing from the project, so a tool can load one by file path
- Never delete, never replace (T1, T2): move, rename, report; MD5 before settling a collision
- Tools are dry-run by default; writes need `--apply` and are journalled (T3)
- Every `PipelineStage` carries a one-sentence `description`
- Isolated test runs must override **all** configured paths, not some

## CONVENTIONS — LEGACY CLI

- **One import root**: always `src.<...>`; a bare `common.x` / `constants.x` fails `tests/test_legacy_cli_package.py`. Nothing outside `src/legacy_cli/` imports it at load time
- Task functions **must** be named `_TASK_*()` — enforced at runtime by `verify_if_function_is_a_task`
- Every task gets `@print_current_task_name` + `@display_timing` decorators
- Global state lives in `legacy_cli/common/globals.py` as bare module variables
- Imports use explicit multi-line `from X import Y` (one per line with `\`)
- Print-based logging with `Colorise.*` for terminal colours
- Bare `except:` blocks (no exception type) are accepted project-wide pattern
- Path building uses `full_path_of(folder_name, ...)` helper, never raw `os.path.join`
- Duplicate detection uses MD5 comparison via `file_md5()` before overwriting
- Stale `._exif` files cleaned before regeneration in pipeline

## ANTI-PATTERNS (LEGACY CLI — do not copy into the pipeline)

- Bare `except:` without exception type — **accepted but don't add new ones**
- `print()` as logging — no structured logging anywhere
- Mutable global counters mutated across module boundaries
- No `if __name__ == "__main__":` guards in several modules (side effects on import)
- Python 2 files in repo: `legacy_cli/sortHDRfiles (cleaner).py` and `legacy_cli/rename_photo_subfolders.py` use the `print` statement

## COMMANDS

```bash
# Launch the pipeline with its dashboard
_photosorter_ui.bat
# The same, opening the window even with "open_browser": false
_photosorter_window.bat
# Launch the legacy CLI
_photosorter.bat

# Restructure an existing archive: re-time -> canonicalise -> reconcile ->
# group -> reconcile -> canonicalise -> mark groups -> check -> fix against
# ARCHIVE_STANDARD.md. Dry run by default; .ps1 is the same, for PowerShell.
_restructure_archive.bat
_restructure_archive.bat "d:\__PHOTOS_BACKUP" --year 2024 --apply
# Re-time shots against timezone.json only (step 0), for one month
_restructure_archive.bat --steps 0 --from 2026-09-01 --to 2026-09-30
# What clock was every camera on? (read-only; also writes an HTML page)
poetry run python tools/timezone_visualiser.py --year 2026 --open
# Where did clocks change or trips begin? (read-only, paste-ready lines)
poetry run python tools/clock_evidence_report.py --year 2026
# --year ALL: every year the root holds, oldest first, one run each (PS-6)
_restructure_archive.bat "d:\__PHOTOS_BACKUP" --year ALL --apply

# Run tests
poetry run pytest
```

## NOTES

- Requires `PHOTO_BASE_FOLDER` environment variable (set via `SETX`)
- Depends on external binaries: `exiftool.exe`, IrfanView, Canon DPP, Sony IED
- ExifTool wrapper: `pip install git+https://github.com/smarnach/pyexiftool.git`
- Project uses Poetry; `_photosorter.bat` auto-installs missing deps
- `git push`/`fetch` over HTTPS on this machine can fail with `OpenSSL: unable
  to get local issuer certificate` — Norton's SSL-inspection root cert isn't
  in git-for-windows' bundled OpenSSL trust store. Fix per-command with
  `git -c http.sslBackend=schannel push …` (uses the Windows cert store,
  which already trusts it), or set it once with
  `git config --global http.sslBackend schannel`.
