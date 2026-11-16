# ARCHIVE_STANDARD.md review and repo clean-up — action plan

**Written:** 2026-11-13, against `ARCHIVE_STANDARD.md` v1.8 and commit `f554610`.

The standard's rules are sound. It has about a dozen real contradictions, and
its size comes from mixing three documents into one. All 1,721 lines were read
and the suspicious claims checked against the code. Nothing was changed and no
tests were run while producing this plan.

Tick items off as they are done. Item numbers are stable; cite them in commits.

## Why the standard is slow to work with

- **Three documents in one file.** The 145 KB mixes normative rules, rationale
  and history (the §9 changelog, the "Settled" notes, the "what was wrong with
  the first" passages), and repo implementation status (the "Implemented"
  notes, most of §7). `AGENTS.md` tells every session to read all of it first.
- **§8 is called normative but nothing holds it to the code.**
  `tools/archive_compliance.py` reads exactly two fields from it (`geodata`,
  `day_boundary`) with a hand-rolled parser. The rest has drifted, which is
  where most of the contradictions below sit.

## Phase 1 — fix contradictions in the standard (small edits)

- [x] **1. Stale time-only span ends.** C7/C9 say the end is always a full
  stamp, but three examples still show `___16.20.31` / `___02.01.41`: N11, C1a
  (`Powrot`) and the `pier` group in the §3 tree. §8 repeats the error:
  `range_end_forms` lists `___HH.MM.SS` as current, and a comment says
  "same-day is time only".
- [x] **2. §3 example tree breaks its own rules.**
  - The Norway group (starts 2026-08-20) sits under `07. July`, against P5/C12.
  - `2026-08-27_(Sat)` should be `(Thu)`, as the same date is written elsewhere.
  - The `pier` group starts 14.02.55 but its only child starts 14.31.09,
    against C5.
  - `2026-07-18` is listed after the August folder.
- [x] **3. Year-level `__DUPLICATES`.** S7b and the §4 table say "read, never
  written". The S7 "Implemented" note and `duplicates_folder` in
  `tools/restructure_archive.py` fall back to writing there. Decide which is
  right and fix the other.
- [x] **4. File grammar, two versions.** The §5 header still shows
  `[_RAW][_EXT][_EDT]` (legacy per F3b) and omits the author marker; §8
  `files.grammar` is the correct one.
- [x] **5. F6 sends extractions to `__EXTRACTED`**, which §8 lists as legacy;
  it should be `__RAW_EXTRACTED_JPGS`.
- [x] **6. §8 `to_split` regex uses `[divecswf]`**, with no `n`. The code
  accepts `n` (`COUNT_LETTERS` in `grouping_names.py`).
- [x] **7. Group marker in §8.** `folder_tail.markers` lists `___GROUP_`, which
  is also in `legacy_markers`; current is `___GROUP___`. §7 still says
  "Maintains the `__GROUP` marker". `legacy_name_shapes` lacks the v1.3–v1.5
  shape.
- [x] **8. F1 exemptions are miscounted.** F1 says "one exemption", V10 "the
  one", D5 "the second", and §8 lists three. H10's `_2_shot.jpg._exif` and
  `.gpx` files are unstamped too. State which files F1 applies to instead of
  listing exemptions.
- [x] **9. S2 lists four nesting exceptions; X11 says `__EXIF` is "the single
  exception".**
- [x] **10. Smaller wording slips.**
  - F8 says the author marker is written "last", but ordinals and suffixes
    follow it.
  - S5 prose says "two retired names"; the code and §8 have four.
  - `_LOWRES` is `_LOWRES_<md5>_<n>` in F4 and bare in §8.
  - The v1.7 note and `AGENTS.md` say K1–K10, but K11 exists.
  - M9 mentions "other tool records in `__HASHES`"; the §4 table says the
    manifest is the only one.
  - `__GEOLOCATIONS` is "tool" in the §4 table and "hand" in C3a.
  - §8 `year_level_migrates_to_event_level` carries a pre-S7b comment.
- [x] **11. Numbering.** §0–§0.3 sit inside §1; "5.1 Videos" comes after 5.3
  while 5.1a/5.1b are about something else; the C table runs C14, C16, C15a,
  C15b, C15c, C15; "Settled — v1.0" floats after §4.2.

## Phase 2 — ambiguities that need a decision

- [ ] **12. Unkeyed derivatives have two resting places.** D3 says the leaf's
  `__EDITED`; S6 says the leaf's `__PROCESSED`. Pick one or state when each
  applies.
- [x] **13. P4 allows "an allowed subfolder (§4)" directly under a month
  folder**, but §4 says those live inside a dated folder.
- [x] **14. N3 "earliest file" is underspecified.** Top level only, or the
  subtree including `__RAW`, `__DUPLICATES` and unstamped
  `__VIDEOS_TO_RENAME` files?
- [x] **15. Does `manifest.tsv` count?** M9 says it is not a file of the event,
  but no `__HASHES` exclusion was found in the count code. Verify before the
  manifest writer is committed, or a sealed empty folder stops being `EMPTY`.
- [x] **16. K2 derives stamps from the sidecar's `Date/Time Original`**, while
  F9a-i and X16b say a sidecar can describe a different file. Say why it is
  safe here or add a check.
- [ ] **17. Extensions.** `.mpo` is in `raw_images` while `__3D` is described
  as holding MPO; M2's example uses `.CR3`, which is not in the list; no
  `.mts`/`.3gp`/`.m4v`. Confirm against what the archive holds.
- [x] **18. T2 is written as a Python call** (`os.rename`, not `os.replace`).
  On Linux, where the NAS index runs, `os.rename` replaces silently. State the
  rule as "no-replace".
- [x] **19. Marker lifecycle is never stated in one place.** Add a short table
  of when a folder is date-only, `__TO_SPLIT__`, `__TO_LABEL__`, named or
  `EMPTY`, and what moves it between them.
- [x] **20. Add a glossary.** Media, representative, subject, companion,
  sidecar, unit, leaf, group and event folder are used loosely; X6 calls
  previews sidecars while §8 `sidecars.extensions` is only `._exif`.

## Phase 3 — restructure the standard (the biggest gain)

- [x] **21. Split into three files.**
  - `ARCHIVE_STANDARD.md`: rules, grammars and examples only — the part to
    hand to third parties.
  - `docs/ARCHIVE_STANDARD_RATIONALE.md`: §9, the "Settled" notes and the long
    "why" paragraphs, keyed by rule ID.
  - `docs/ARCHIVE_STANDARD_STATUS.md`: one table of rule, status (enforced /
    reported / unbuilt), module and test, replacing every scattered
    "Implemented" note and most of §7.
- [x] **22. Move §8 to `archive_standard.yaml`** and add a test that compares
  its regexes, markers, count letters and extensions with `stamps.py`,
  `grouping_names.py`, `taxonomy.py` and `default_config()`. That would have
  caught items 1, 6 and 7.
- [x] **23. Add a one-page rule index** (ID and a one-line summary) at the top,
  and change `AGENTS.md` from "read it all" to "read the index, then the
  section you touch".

## Phase 4 — repo hygiene (low risk)

- [x] **24. `AGENTS.md` is stale and loaded every session.** It says v1.0,
  "steps 7 and 8 are placeholders", a "seven-step" tool, "1 test file
  (6 cases)" (there are 41), and its conventions describe the legacy CLI
  (`_TASK_*`), not the pipeline.
- [x] **25. Untrack `_Backup/`** (61 MB, including images) and
  `src/photosorter.egg-info/`. Use `git rm --cached` only, with no history
  rewrite, given the Dropbox risk.
- [x] **26. Remove dead packaging and launchers.**
  - `setup.py` and `requirements.txt` disagree with `pyproject.toml`.
  - `_photomover.bat` calls `photo_mover_from_ready.py`, which does not exist.
  - `setup_venv.bat` and `activate_venv.bat` hardcode a venv path.
  - `rearchitecture_ChatGPT-4o-2024-08-08.md` is an old planning note.
- [x] **27. `src/dashboard/` looks unused**; the README names
  `src/pipeline/static/` as the dashboard. Confirm, then delete.
- [ ] **28. Ten AI-harness folders carry identical openspec skills** (about 80
  files). Keep the ones in use.
- [ ] **29. `README.md` (1,249 lines) restates the naming convention and about
  480 lines of maintenance-tool docs.** Cut it to an overview that links to
  the standard.
- [x] **30. Stale section banners in `restructure_archive.py`** ("Steps 1 and
  3 — canonicalise", "Step 2 — group") no longer match the docstring's 0–8
  numbering.

## Phase 5 — code splits (only where it pays)

- [x] **31. `tools/restructure_archive.py` (4,113 lines).** Split along its
  existing banners into a `tools/restructure/` package: console and frames,
  issues, target resolution, journal, one module per step, and the run. Do one
  section per commit, with `tests/test_restructure_archive.py` (2,722 lines)
  split to match (done 2026-11-16). The most valuable split and the riskiest, so do it after
  Phase 3.
- [x] **32. One loader for tools.** The fake-`src`-package boilerplate is
  repeated in `restructure_archive.py`, `clock_tools_common.py`,
  `write_hash_manifests.py`, `canonicalise_timestamp_names.py` and
  `unwrap_grouper_prefixes.py`. Move it to a single `tools/_loader.py`.
- [x] **33. `src/core.py` (1,909 lines).** Split into config, filesystem
  operations, collision resolver and safety validation, with `core`
  re-exporting. Worth doing only when next working in it.
- [x] **34. Legacy CLI.** `src/main.py`, `common/`, `constants/constants.py`,
  `folder_sorter.py` and the `photo_util_*` scripts force two import roots
  (`common.common` and `src.common`). If it is no longer run, move it under
  `src/legacy_cli/`; `other_image_classifier.py` and `move_other_images.py`
  must stay, because pipeline stages import them.

**Leave alone:** `companion_matching.py`, `grouping_names.py` and
`timezone_engine.py`. They are large but cohesive, and the standard relies on
them being single leaf modules.

## Order and effort

Phases 1 and 4 are an afternoon each and independent. Phase 2 needs decisions
from the archive owner. Phase 3 is the one that makes future work faster.
Phase 5 follows Phase 3.

## Progress notes

- **2026-11-13 — Phase 1 done** (items 1–11). Item 3 settled as "the standard
  follows the code": S7b allows the year-level `__DUPLICATES` as a last resort.
- **2026-11-15 — Phase 2, the items the code already answers** (13, 14, 16, 18,
  19, 20) are written into the standard, each as a clarification of existing
  behaviour. Phase 4 items 24, 25, 26 and 30 are done.
- **Item 15 — fixed 2026-11-15** (`BOOKKEEPING_KEYS` in `taxonomy.py`). Before the fix: Nothing in the count code skips
  `__HASHES`, so a `manifest.tsv` counts into `s` and stops a folder reading
  `EMPTY`. The standard now says M9's second half is not enforced. Fix in
  `nested_contents` / the count helpers before manifests are written at scale.
- **Item 17 — half done.** M2's example now uses `.CR2`. Whether `.mpo` is RAW
  and which video and RAW extensions are missing needs the archive owner.
- **Item 12 — open.** D3 (`__EDITED`) versus S6 (`__PROCESSED`) is a rule
  decision; nothing implements either yet.
- **Items 27–29 — open.** `src/dashboard/` is confirmed unused by
  `src/server.py` (it serves `src/pipeline/static`), not yet deleted. Which
  harness folders to keep, and the README cut, need the owner's say.
- **2026-11-15 — Phase 3 done** (items 21–23). The standard is 740 lines (was
  1,721): §8 is `archive_standard.yaml`, held to the code by
  `tests/test_standard_yaml_matches_code.py`; implementation notes are in
  `docs/ARCHIVE_STANDARD_STATUS.md`; rationale and amendment history in
  `docs/ARCHIVE_STANDARD_RATIONALE.md`. Blocks were moved, not rewritten. Rule
  rows still carry their own reasoning inline; trimming those is a further pass.
  The status summary table is section-level, built from the old notes — the
  G-rules and F8 never had a note and are marked unverified.
- **2026-11-16 — item 31 done, except the test file.** `tools/restructure_archive.py`
  is now a 460-line front door (its docstring and re-exports) over the
  `tools/restructure/` package of thirteen modules, the largest 790 lines. Bodies
  were moved verbatim by a script that generated only the import lines and
  checked the import graph is acyclic. `tests/test_restructure_archive.py`
  (2,700+ lines) is **not** split yet. Item 32 (one loader for the tools) is
  still open; `restructure/base.py` now holds this tool's copy.
- **2026-11-16 — the restructure tests are split** to match the package:
  `tests/test_restructure_{targets,grouping_step,empty_folders,reconcile_step,
  group_markers,console,runner}.py` (150–680 lines each) over
  `tests/restructure_support.py`, which holds the loaded tool, the `config` and
  `fake_grouper` fixtures and the helpers more than one file builds archives
  with. The old file's 182 tests are the same 182, by name; bodies were moved
  verbatim and only imports and docstrings are new.
- **2026-11-16 — item 32 done.** `tools/tool_loader.py` (stdlib only) holds
  `load_by_path`, `stub_src_packages` and `import_src`; the canonicaliser,
  `unwrap_grouper_prefixes`, `clock_tools_common`, `write_hash_manifests` and
  `restructure/base` use it, and each puts its own folder on `sys.path` first.
  `tests/test_tool_loader.py` fails if a tool defines its own loader.
  `archive_compliance.py`, `clock_evidence_report.py` and
  `timezone_visualiser.py` needed no change (they import through a stub their
  caller already set). Item 5 of the 'defined more than once' list in the
  standard (§7) is unaffected: that is about `file_md5`.
- **2026-11-16 — item 33 done.** `src/core.py` is the package `src/core/`:
  `models` 90, `config` 530, `fileops` 115, `media` 105, `context` 445,
  `pipeline` 275, `safety` 295, `collisions` 180 lines, re-exported from
  `src/core/__init__.py`. Bodies moved verbatim; the only code changes are
  `project_root()` (`parents[2]`, one folder deeper) and that the config
  module's logger is now named `src.core.config`. `tests/conftest.py`'s sandbox
  guard patches every part that binds a file primitive (checked by mutation:
  the new tests fail if it does not). Item 34 (legacy CLI) and 12, 17, 27-29
  remain open.
- **2026-11-16 — item 34 done.** The legacy CLI is `src/legacy_cli/`
  (`cli.py` holds the `_TASK_*` functions split out of `main.py`; `common/`,
  `constants.py`, `decorators.py`, `folder_sorter.py` and the photo utilities
  moved verbatim). `src/main.py` is only the entry point and imports the legacy
  package when `--cli` is given. All imports go through `src.`; `src` is no
  longer on the test `pythonpath`. `CAMERA_UPLOADS_PATH`, `MY_CAMERA_SYMBOLS` and
  `SUBROUTINE_LOG_INDENTATION` moved to the leaf `src/constants/camera_uploads.py`
  so the two shared modules no longer need `PHOTO_BASE_FOLDER`. Found on the way:
  `rename_photo_subfolders.py` is a second Python 2 script (it did not compile
  before either). Behaviour change: `--ui` no longer imports the legacy modules,
  so it no longer needs the `PHOTO_BASE_FOLDER` variable set before start-up
  (the chosen root is still exported before the stages load).
- **2026-11-16 — item 27 done.** `src/dashboard/` (an earlier `app.js`,
  `index.html`, `style.css`) deleted: `src/server.py` serves
  `src/pipeline/static`, and nothing referenced the old folder. It is in git
  history if wanted.
