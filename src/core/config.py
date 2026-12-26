"""Configuration: the defaults, loading and saving ``config.json`` with ``timezone.json``
overlaid, path normalisation, and the photo roots.

Also the questions the rest of the pipeline asks of a config -- which extensions are
media, which folders are protected (``__DONT_MOVE``) -- so each has one definition (T8).
"""

import json
import logging
import os
from pathlib import Path

from src.core.models import (
    PipelineConfigError,
)

CONFIG_FILE_NAME = "config.json"


# The parallel archive trees -- a local disk, a second disk, the NAS -- each
# with the same layout below it. Any of them can be the root a run works on.
PHOTO_ROOTS_KEY = "photo_roots"


# The travel/clock data is hand-edited and conceptually separate from the app
# config, so it lives in its own sibling file (Decision 9). The loader overlays
# it onto the config dict so the rest of the code keeps reading config["..."].
TIMEZONE_FILE_NAME = "timezone.json"


# Which keys it holds is the engine's to say (T8), so it is asked, lazily:
# importing src.pipeline_stages here would import every stage, and they import
# this module.
DEFAULT_COLLISION_THRESHOLD = 0.5


DEFAULT_DASHBOARD_PORT = 8888


DEFAULT_RETRY_ATTEMPTS = 5


DEFAULT_RETRY_DELAY_SECONDS = 0.2


# How often a stage blocked on a prompt re-checks for an abort. NOT a timeout:
# the wait itself is unbounded (see PipelineContext.await_prompt).
PROMPT_POLL_SECONDS = 0.25


def project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def default_config() -> dict:
    photo_base_folder = os.environ.get("PHOTO_BASE_FOLDER", r"c:\__PHOTOS")
    root_folder = str(Path(photo_base_folder)) if photo_base_folder else r"c:\__PHOTOS"
    working_folder = Path(root_folder) / "____INGEST_PIPELINE"

    return {
        "dashboard": {
            "host": "127.0.0.1",
            "port": DEFAULT_DASHBOARD_PORT,
            "open_browser": True,
            # Start the pipeline as soon as the dashboard is up.
            "auto_run": True,
        },
        "paths": {
            "root_folder": root_folder,
            "working_folder": str(working_folder),
            "inbox_folder": str(working_folder / "INBOX"),
            "ready_folder": str(working_folder / "READY"),
            "temp_folder": str(working_folder / ".TMP"),
            "legacy_unsorted_folder": str(Path(root_folder) / "____TO_SORT" / "____UNSORTED"),
            "legacy_ready_folder": str(Path(root_folder) / "____TO_SORT" / "__READY"),
            "camera_uploads": "c:/Users/luxxa/Dropbox/Camera Uploads",
            "ingest": {
                "camera_uploads": "c:/Users/luxxa/Dropbox/Camera Uploads",
            },
            "unsorted_folder": str(working_folder / "INBOX"),
            "temp_root": str(working_folder / ".TMP"),
        },
        "extensions": {
            "lossy_images": [".jpg", ".jpeg"],
            "other_images": [".png", ".gif", ".bmp", ".tif", ".tiff", ".webp", ".heic", ".heif"],
            "raw_images": [".arw", ".cr2", ".crw", ".dng", ".mpo", ".rw2"],
            "videos": [".mp4", ".mov", ".avi"],
            "sidecars": ["._exif"],
            # Camera thumbnails and low-res proxies. Sidecars, not media
            # (ARCHIVE_STANDARD.md X6): a ".thm" counted as a lossy image
            # inflates a folder's image count and can be picked as a shot's
            # representative in place of the picture it is a thumbnail of.
            "previews": [".thm", ".lrv"],
        },
        "external_tools": {
            "exiftool": "exiftool",
            "irfanview": r"c:\_[SOFT] - Grafika\__Browsers, Viewers\IrfanView\i_view32.exe",
            "dpviewer": r"c:\Program Files (x86)\Canon\Digital Photo Professional\DPPViewer.exe",
            "sony_converter": r"c:\Program Files\Sony\Imaging Edge Desktop\ied.exe",
        },
        "camera_symbols": {
            "": "NOID",
        },
        # Who took the shot, as opposed to what took it. Same shape as
        # camera_symbols: name -> short symbol. The empty key is the
        # archive owner and maps to no symbol, so the owner's own media
        # carries no marker and nothing already in the archive is renamed.
        # There is no built-in table -- camera models are universal, the
        # people in one person's archive are not.
        "author_symbols": {
            "": "",
        },
        "collision": {
            "significantly_smaller_ratio": DEFAULT_COLLISION_THRESHOLD,
            "duplicate_suffix": "_DUPE",
            "low_res_suffix": "_LOWRES",
            "differing_suffix": "_DIFF",
        },
        # A capture at or before this time belongs to the previous day's folder
        # (ARCHIVE_STANDARD.md N7) -- a night that runs past midnight is one
        # event. Top level, not in "legacy": every stage depends on it, and the
        # legacy block is for compatibility shims. day_boundary() still reads
        # the old location so an existing config.json keeps working.
        "day_boundary_time": "04.44.44",
        "legacy": {
            "date_folder_suffix": " - 1. ######",
            "raw_marker": "RAW__",
            "subfolders": {
                "raw": "##   RAWs   ##",
                "exif": "##   EXIFs   ##",
                "unsupported": "##   UNSUPPORTED EXTENSIONS   ##",
                "empty": "##   EMPTY FILES   ##",
                "not_enough_info": "##   NOT_ENOUGH_INFO FILES   ##",
                "duplicate_file_names": "##   DUPLICATE_FILE_NAMES FILES   ##",
                "old_exif": "old_EXIF"
            }
        },
        # No "taxonomy" block on purpose. The subfolder names live in exactly
        # one place -- src/pipeline_stages/taxonomy.py, per ARCHIVE_STANDARD.md
        # rule T8 -- and taxonomy_folder() falls through to DEFAULT_TAXONOMY
        # there. Restating them here would be a second list to keep in step, and
        # save_config() would then bake a stale copy into every config.json.
        # A config file may still override an individual key.
        "provenance": {
            "dont_move_folder": "__DONT_MOVE",
            "journal_folder": ".JOURNAL",
            "geodata_extensions": [".gpx"],
        },
        # Final review step: open the external screenshot-grouper GUI (shared
        # with the Mac workflow) on each freshly sorted, ungrouped event folder
        # so the day can be split into named sub-events. Off until its
        # python/project paths are configured. max_folders caps how many GUIs
        # a single run will open (0 = no limit).
        "screenshot_grouping": {
            "enabled": False,
            "python": "",
            "project_path": "",
            "max_folders": 0,
        },
        # Hold the run until this batch's event folders have really been named,
        # and re-resolve their paths afterwards. `null` follows
        # screenshot_grouping.enabled: a run that opened the grouper is a run
        # where naming was expected, and one that did not is not worth blocking.
        "grouping_review": {
            "enabled": None,
        },
        # After grouping, move each shot's RAW/EXIF/video companions to follow
        # its representative image into the new sub-event folder.
        "companion_reconciliation": {
            "enabled": False,
        },
        # Lift the video a motion photo carries into __VIDEOS_EXTRACTED beside
        # it (ARCHIVE_STANDARD.md X16). The still itself is never rewritten.
        "embedded_video_extraction": {
            "enabled": True,
        },
        # Copy what is dropped into the NAS inbox (paths.ingest.nas_inbox)
        # into the INBOX, verify each copy, then park the original under
        # harvested_folder on the NAS. A file is taken only once it has not
        # changed for settle_seconds. Off until a NAS inbox is configured.
        "nas_harvest": {
            "enabled": False,
            "settle_seconds": 300,
            "harvested_folder": "__HARVESTED",
        },
        # Archive restructuring repairs genuinely missing RAW metadata after
        # tolerant historical-name matching (ARCHIVE_STANDARD.md X14).
        "raw_sidecar_generation": {
            "enabled": True,
        },
        # Camera clocks, trips and calibrations (openspec change
        # camera-time-correction). Held in timezone.json, overlaid here; empty
        # means no shot is ever shifted.
        "home": "GB",
        "mobiles": [],
        "trips": [],
        "camera_clocks": [],
        "calibrations": [],
        "safety": {
            "enabled": True,
            "hash_chunk_size": 1024 * 1024,
        },
        "retry": {
            "attempts": DEFAULT_RETRY_ATTEMPTS,
            "delay_seconds": DEFAULT_RETRY_DELAY_SECONDS,
        },
    }


def merge_dicts(defaults: dict, overrides: dict) -> dict:
    merged = dict(defaults)
    for key, value in overrides.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = merge_dicts(merged[key], value)
        else:
            merged[key] = value
    return merged


def _confine_ingest_paths(paths: dict, root_path: Path, declared_paths: dict,
                          declared_roots: list[Path] = ()) -> None:
    # Ingest sources are read-and-emptied: the pipeline harvests files out of
    # them and into the run's own tree. An absolute one pointing outside the
    # tree this run was told to operate on would therefore drain the real
    # Dropbox folder into a scratch tree — the --base-folder override and the
    # partial-scratch-config cases both hit this, because default_config()
    # hardcodes the real Camera Uploads path and _reroot() cannot map a path
    # that was never under the old root.
    #
    # So an external ingest path is trusted only when the config file declared
    # it *and* declared the very root this run resolved to -- as root_folder,
    # or as one of the photo roots, which are all treated alike. Anything else
    # is confined to the root, which for a scratch run means a folder that
    # simply does not exist and the harvest stages skip.
    logger = logging.getLogger(__name__)
    declared_root = declared_paths.get("root_folder") or declared_paths.get("photo_base_folder")
    root_is_declared = (
        (declared_root is not None and Path(declared_root) == root_path)
        or root_path in declared_roots
    )

    def confine(value: str, key: str, declared: bool) -> str:
        path = Path(value)
        if not path.is_absolute():
            return str(root_path / path)
        # Pass the original string back rather than str(Path(...)): rewriting
        # separators here would churn the user's config.json on every save.
        if path.is_relative_to(root_path):
            return value
        if declared and root_is_declared:
            return value
        confined = root_path / path.name
        logger.warning(
            "Ingest path %s=%s lies outside the run root %s and was not configured "
            "for it; using %s instead so this run cannot harvest from it.",
            key, path, root_path, confined,
        )
        return str(confined)

    camera_uploads = paths.get("camera_uploads")
    if isinstance(camera_uploads, str) and camera_uploads:
        paths["camera_uploads"] = confine(
            camera_uploads, "camera_uploads", "camera_uploads" in declared_paths
        )

    ingest = paths.get("ingest")
    if isinstance(ingest, dict):
        declared_ingest = declared_paths.get("ingest")
        declared_ingest = declared_ingest if isinstance(declared_ingest, dict) else {}
        for key, value in list(ingest.items()):
            if isinstance(value, str) and value:
                ingest[key] = confine(value, f"ingest.{key}", key in declared_ingest)


def normalize_config_paths(config: dict, base_folder: str | Path | None = None,
                           declared_config: dict | None = None) -> dict:
    paths = config.setdefault("paths", {})
    persisted_root = paths.get("root_folder") or paths.get("photo_base_folder")
    root_folder = base_folder or persisted_root or os.environ.get("PHOTO_BASE_FOLDER") or r"c:\__PHOTOS"
    root_path = Path(root_folder)
    if root_path.name == "____TO_SORT":
        root_path = root_path.parent
    if not root_path.is_absolute():
        root_path = Path(os.environ.get("PHOTO_BASE_FOLDER", r"c:\__PHOTOS")) / root_path

    # Absolute working paths persisted under the old root must follow a root
    # override; otherwise a --base-folder run reads from the real tree while
    # writing into the override tree. Paths outside the old root are deliberate
    # external locations and stay untouched.
    old_root = Path(persisted_root) if persisted_root else None

    def _reroot(path: Path) -> Path:
        if old_root is None or not path.is_absolute():
            return path
        try:
            return root_path / path.relative_to(old_root)
        except ValueError:
            return path

    working_folder = paths.get("working_folder") or "____INGEST_PIPELINE"
    working_path = _reroot(Path(working_folder))
    if not working_path.is_absolute():
        working_path = root_path / working_path

    inbox_folder = paths.get("inbox_folder") or paths.get("unsorted_folder") or "INBOX"
    inbox_path = _reroot(Path(inbox_folder))
    if not inbox_path.is_absolute():
        inbox_path = working_path / inbox_path.name

    ready_folder = paths.get("ready_folder") or "READY"
    ready_path = _reroot(Path(ready_folder))
    if not ready_path.is_absolute() or ready_path.name == "__READY":
        ready_path = working_path / "READY"

    temp_folder = paths.get("temp_folder") or paths.get("temp_root") or ".TMP"
    temp_path = _reroot(Path(temp_folder))
    if not temp_path.is_absolute():
        temp_path = working_path / temp_path

    legacy_unsorted = _reroot(Path(paths.get("legacy_unsorted_folder") or (root_path / "____TO_SORT" / "____UNSORTED")))
    if not legacy_unsorted.is_absolute():
        legacy_unsorted = root_path / legacy_unsorted
    legacy_ready = _reroot(Path(paths.get("legacy_ready_folder") or (root_path / "____TO_SORT" / "__READY")))
    if not legacy_ready.is_absolute():
        legacy_ready = root_path / legacy_ready

    paths["root_folder"] = str(root_path)
    paths["working_folder"] = str(working_path)
    paths["inbox_folder"] = str(inbox_path)
    paths["ready_folder"] = str(ready_path)
    paths["temp_folder"] = str(temp_path)
    paths["legacy_unsorted_folder"] = str(Path(legacy_unsorted))
    paths["legacy_ready_folder"] = str(Path(legacy_ready))
    paths["unsorted_folder"] = str(inbox_path)
    paths["temp_root"] = str(temp_path)
    paths.pop("photo_base_folder", None)

    declared_paths = (declared_config or {}).get("paths")
    _confine_ingest_paths(
        paths,
        root_path,
        declared_paths if isinstance(declared_paths, dict) else {},
        photo_roots(declared_config or {}),
    )
    return config


def photo_roots(config: dict) -> list[Path]:
    """The configured photo roots, in order, each once; empty when none are."""
    entries = config.get(PHOTO_ROOTS_KEY)
    roots: list[Path] = []
    for entry in entries if isinstance(entries, list) else []:
        if isinstance(entry, str) and entry.strip():
            root = Path(entry)
            if root not in roots:
                roots.append(root)
    return roots


def declared_root_folder(config_path: str | Path | None = None) -> str | None:
    """The root_folder config.json names, whatever root this run was given."""
    path = Path(config_path) if config_path else project_root() / CONFIG_FILE_NAME
    try:
        with path.open("r", encoding="utf-8") as handler:
            paths = json.load(handler).get("paths", {})
    except (OSError, ValueError, AttributeError):
        return None
    root = paths.get("root_folder") if isinstance(paths, dict) else None
    return root if isinstance(root, str) and root else None


def timezone_file_path(config_path: str | Path | None = None, config: dict | None = None) -> Path:
    base = Path(config_path).parent if config_path else project_root()
    override = (config or {}).get("timezone_file")
    if override:
        candidate = Path(override)
        return candidate if candidate.is_absolute() else base / candidate
    return base / TIMEZONE_FILE_NAME


def _load_timezone_file(config: dict, config_path: str | Path | None) -> None:
    # Overlay the dedicated timezone file over whatever is (or isn't) inline in
    # config.json. The file wins, so it is the source of truth once present.
    tz_path = timezone_file_path(config_path, config)
    if not tz_path.exists():
        return
    try:
        with tz_path.open("r", encoding="utf-8") as handler:
            data = json.load(handler)
    except (json.JSONDecodeError, OSError):
        logging.getLogger(__name__).warning("Could not read timezone file %s", tz_path)
        return
    if isinstance(data, dict):
        from src.pipeline_stages.timezone_engine import SUPERSEDED_KEYS, TIMEZONE_KEYS

        for key in (*TIMEZONE_KEYS, *SUPERSEDED_KEYS):
            if key in data:
                config[key] = data[key]


def load_config(config_path: str | Path | None = None, base_folder: str | Path | None = None) -> dict:
    path = Path(config_path) if config_path else project_root() / CONFIG_FILE_NAME
    defaults = default_config()
    if not path.exists():
        # Nothing was declared for this tree, so the hardcoded default ingest
        # paths are not trusted for it.
        config = normalize_config_paths(defaults, base_folder, declared_config={})
    else:
        with path.open("r", encoding="utf-8") as handler:
            loaded = json.load(handler)
        if not isinstance(loaded, dict):
            raise PipelineConfigError(f"Config file must contain an object: {path}")
        config = normalize_config_paths(merge_dicts(defaults, loaded), base_folder, declared_config=loaded)
    _load_timezone_file(config, config_path)
    _warn_timezone_config(config)
    return config


def _warn_timezone_config(config: dict) -> None:
    # Said at load time, because a wrong "from" frame or a clock setting typed as
    # drift fails silently otherwise. Errors stop retiming where it runs; here
    # they are only announced.
    from src.pipeline_stages.timezone_engine import validate_timezone_config

    for message in validate_timezone_config(config):
        logging.getLogger(__name__).warning("timezone config: %s", message)


def relativize_config_paths(config: dict) -> dict:
    # Stored configs keep only root_folder absolute; every working path under
    # it is persisted relative so the base folder can be swapped via CLI.
    relativized = json.loads(json.dumps(config))
    paths = relativized.get("paths", {})
    root = paths.get("root_folder")
    if not root:
        return relativized
    root_path = Path(root)
    for key, value in paths.items():
        if key in ("root_folder", "ingest") or not isinstance(value, str):
            continue
        try:
            paths[key] = str(Path(value).relative_to(root_path))
        except ValueError:
            continue
    return relativized


def save_config(config: dict, config_path: str | Path | None = None,
                persisted_root: str | Path | None = None) -> None:
    """Write *config* out.

    ``persisted_root`` is the root_folder to write in place of the one this run
    works on: a run on another photo root must not make that root the default
    for every run after it. The working paths are stored relative, so they
    follow whichever root is written.
    """
    path = Path(config_path) if config_path else project_root() / CONFIG_FILE_NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    serializable = relativize_config_paths(config)
    if persisted_root:
        serializable.setdefault("paths", {})["root_folder"] = str(persisted_root)

    # Split the timezone/travel data into its own file; keep it out of config.json.
    from src.pipeline_stages.timezone_engine import SUPERSEDED_KEYS, TIMEZONE_KEYS

    tz_data = {key: serializable.pop(key) for key in TIMEZONE_KEYS if key in serializable}
    for key in SUPERSEDED_KEYS:
        serializable.pop(key, None)
    with path.open("w", encoding="utf-8") as handler:
        json.dump(serializable, handler, indent=2, sort_keys=True)
        handler.write("\n")

    if tz_data:
        tz_path = timezone_file_path(config_path, config)
        tz_path.parent.mkdir(parents=True, exist_ok=True)
        with tz_path.open("w", encoding="utf-8") as handler:
            json.dump(tz_data, handler, indent=2, sort_keys=True)
            handler.write("\n")


def normalize_suffix(suffix: str) -> str:
    return suffix.lower()


def media_extensions(config: dict) -> set[str]:
    """The suffixes the pipeline takes in as media, lower-cased."""
    extensions = config.get("extensions", {})
    values = []
    values.extend(extensions.get("lossy_images", []))
    values.extend(extensions.get("raw_images", []))
    values.extend(extensions.get("videos", []))
    return {
        normalize_suffix(value)
        for value in values
    }


def dont_move_folder_name(config: dict) -> str:
    """The name of the folder the pipeline must never touch.

    One definition (T8); ``pipeline_stages.provenance.dont_move_folder``
    delegates here. It lives in core because core is what has to honour it
    first -- the safety snapshot runs before any stage does.
    """
    return config.get("provenance", {}).get("dont_move_folder", "__DONT_MOVE")


def protected_intake_folders(config: dict) -> list[Path]:
    """The `__DONT_MOVE` folders, one per intake root.

    The spec is explicit: the pipeline never reads, moves, renames or deletes
    anything inside these, and the exclusion applies at the **top level of the
    intake folder only** -- a `__DONT_MOVE` nested deeper is an ordinary
    folder and is processed like any other.
    """
    name = dont_move_folder_name(config)
    paths = config.get("paths", {})
    folders: list[Path] = []
    for key in ("unsorted_folder", "inbox_folder", "legacy_unsorted_folder"):
        root = paths.get(key)
        if not root:
            continue
        candidate = Path(root) / name
        if candidate not in folders:
            folders.append(candidate)
    return folders


def is_protected(path: Path, protected: list[Path]) -> bool:
    """Is ``path`` inside one of the protected folders?

    A pure path comparison -- no filesystem access, and case-insensitive on
    Windows, where `is_relative_to` follows the platform's own rules.
    """
    return any(path.is_relative_to(folder) for folder in protected)
