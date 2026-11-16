# SRC — Application Source

> **Target archive layout is defined by `../ARCHIVE_STANDARD.md`** (v1.8,
> settled; what is enforced is in `../docs/ARCHIVE_STANDARD_STATUS.md`). Any change to a stage that creates, moves, renames
> or scans archive folders must be read against it — especially §3
> (`___GROUP___[ ... ]` marking and the `___` span), §4 (the closed set of `__`
> subfolders) and T8 (one definition per rule: the taxonomy lives in
> `pipeline_stages/taxonomy.py`, the timestamp grammar in
> `pipeline_stages/stamps.py`, the folder-tail grammar in
> `pipeline_stages/grouping_names.py`, and nowhere else).

## OVERVIEW

All photosorter application code, in two programs. The **pipeline** (`core/`, `pipeline_stages/`,
`server.py`) is current. The **legacy CLI** (`legacy_cli/`) is the older sequential `_TASK_*()`
script, kept running and not extended. `main.py` is the one entry point for both: `--ui` starts the
pipeline's dashboard, `--cli` imports and runs the legacy CLI.

There is **one import root**: everything imports as `src.<...>`. Nothing may import `common.x` or
`constants.x` by a bare name (`tests/test_legacy_cli_package.py` fails if it does).

## STRUCTURE

```
src/
├── main.py                  # Entry: --ui (pipeline dashboard) or --cli (legacy); loads legacy lazily
├── core/                    # Pipeline core, a package -- see ../AGENTS.md
├── pipeline_stages/         # One module per stage, plus the shared leaf engines
├── server.py                # FastAPI dashboard server
├── utils/                   # checksums, colorise, dimensions, progress, stage_banner
├── constants/
│   ├── months.py            # Leaf: month folder names
│   ├── camera_symbols.py    # Leaf: camera model -> symbol
│   └── camera_uploads.py    # Leaf: Camera Uploads path, "my" cameras, log indent (shared by both programs)
├── move_other_images.py     # Separates "my" camera photos from uploads by EXIF Model (pipeline + legacy)
├── other_image_classifier.py# Sorts the "other images" pile (pipeline + legacy)
└── legacy_cli/              # The legacy CLI -- nothing in the pipeline imports it
    ├── cli.py               # The _TASK_*() functions and legacy_main()
    ├── common/              # common.py: EXIF extraction, rename, path building; globals.py: counters
    ├── constants.py         # All hardcoded paths, cameras, extensions (needs PHOTO_BASE_FOLDER)
    ├── decorators.py        # @print_current_task_name, @display_timing
    ├── folder_sorter.py     # Moves dated photo folders into year/month hierarchy
    ├── organise_date_folders.py     # WIP -- date-based folder organisation
    ├── photo_folder_copier.py       # Selective folder copy by marker file
    ├── photo_util_folder_copier.py  # FolderCopier class
    ├── photo_util_folder_parser.py  # FolderParser class
    ├── rename_photo_subfolders.py   # Python 2 script
    └── sortHDRfiles (cleaner).py    # Python 2 script -- HDR cluster detection
```

## WHERE TO LOOK

| Concern | File | Notes |
|---------|------|-------|
| Legacy task order | `legacy_cli/cli.py` | `legacy_main()` calls 10+ tasks sequentially |
| EXIF parsing & rename | `legacy_cli/common/common.py` | `extract_data_from_exif_file_and_rename_original_image()` |
| Duplicate detection | `utils/checksums.py` | `file_md5()` -- the one definition (T8) |
| Folder creation logic | `legacy_cli/common/common.py` | `create_date_folder()`, `create_missing_folders()` |
| Legacy constants | `legacy_cli/constants.py` | paths, cameras, extensions |
| RAW file routing | `legacy_cli/constants.py` | `RAW_EXTENSIONS__FOLDERS_MAP` |
| Terminal colours | `utils/colorise.py` | Static methods on `Colorise` class |
| Timing/logging decorators | `legacy_cli/decorators.py` | Enforces `_TASK_` naming convention |
| Folder sorting | `legacy_cli/folder_sorter.py` | `ReadyPhotosFolderMover` class |
| Camera upload separation | `move_other_images.py` | Filters by EXIF:Model vs `MY_CAMERA_SYMBOLS` (`constants/camera_uploads.py`) |

## CONVENTIONS

- Every task function decorated with `@print_current_task_name` then `@display_timing`
- Functions that are pipeline steps must start with `_TASK_` — verified at runtime
- Imports: explicit multi-line `from X import Y \`, one symbol per line
- Paths: `full_path_of(folder_name, ...)` in `legacy_cli/common/common.py` — never `os.path.join` directly
- No `if __name__ == "__main__":` in most files — side effects on import (e.g. `organise_date_folders.py`)

## ANTI-PATTERNS

- Bare `except:` everywhere — accepted pattern, do not add new ones
- Print-based logging — no logger module used
- Global counters mutated across module boundaries (`COUNTERS` dict)
- Legacy Python 2 files `sortHDRfiles (cleaner).py` and `rename_photo_subfolders.py` still in tree, in `legacy_cli/`
