"""Hash manifests (ARCHIVE_STANDARD section 6.1, rules M1-M9) -- defined here only (T8).

A manifest is ``<dated leaf folder>\\__HASHES\\manifest.tsv``: for every file
below the folder, what a tool last saw -- size, modification time, MD5. A second
tool (the archive index) can then learn a folder's hashes without reading a
photograph. This module is the writer's whole logic: which folders carry one,
which files go in it, how a row is trusted or re-read, the bytes it renders to,
and the replace-through-a-temp-file that is M6's stated exception to T2.

It decides nothing about *whether to write*: that is ``--apply`` (T3), the
caller's. ``plan_folder`` reads (stat only, or hashing when handed a hasher) and
says what the manifest would be; ``write_manifest`` is the only function that
touches the archive.

A **leaf module**, like ``companion_matching``: standard library plus the other
leaf modules (taxonomy, stamps, checksums), so a maintenance tool can run it on
a bare interpreter behind a stub ``src.pipeline_stages`` package.
"""

import os
from pathlib import Path
from typing import Callable, Iterator, NamedTuple

from src.pipeline_stages.stamps import day_prefix
from src.pipeline_stages.taxonomy import taxonomy_folder
from src.utils.checksums import file_md5

MANIFEST_NAME = "manifest.tsv"
TEMP_SUFFIX = ".tmp"
HEADER_LINE = "# archive-manifest v1"
COLUMNS = ("path", "size", "mtime_ns", "algo", "digest")
ALGO = "md5"                                    # M4: the one algorithm written today

# M2: kept out of a manifest. By taxonomy key, so a config that renames a folder
# is followed, and the name is never spelled here (S4).
EXCLUDED_KEYS = ("hashes", "duplicates", "nas_duplicates")

# Characters that cannot be written into a row without breaking its columns.
# Windows forbids all of them in a name; another filesystem may not, so a file
# bearing one is reported and left out rather than corrupting the manifest.
UNREPRESENTABLE = ("\t", "\n", "\r")


class Row(NamedTuple):
    path: str            # relative to the dated folder, "/" separated (M2)
    size: int
    mtime_ns: int
    algo: str
    digest: str


class Seen(NamedTuple):
    """A file as the disk shows it now: no hash yet."""
    path: str
    size: int
    mtime_ns: int


class Plan(NamedTuple):
    """What ``plan_folder`` found. ``rows`` is None when nothing was hashed (dry)."""
    folder: Path
    status: str                  # "new" | "changed" | "unchanged"
    files: int                   # files the manifest covers
    reused: int                  # rows trusted as they were (M5)
    to_hash: int                 # files with no row, or a row M5 does not trust
    dropped: int                 # rows whose file is gone
    text: str | None             # the manifest's content; None for a dry plan
    skipped: tuple               # ((path, reason), ...) files left out of the manifest


# -- Which folders carry a manifest ------------------------------------------

def is_link(entry: os.DirEntry) -> bool:
    """True for a junction, symlink or mount point (T4): never followed."""
    try:
        return bool(entry.stat(follow_symlinks=False).st_reparse_tag)
    except AttributeError:
        return entry.is_symlink()                # not Windows
    except OSError:
        return True                              # unreadable: treated as untrusted


def _subdirectories(folder: Path, refused: list) -> list[os.DirEntry]:
    """Direct subdirectories, sorted; a link or unreadable entry is refused, not entered."""
    try:
        with os.scandir(folder) as scan:
            entries = sorted(scan, key=lambda entry: entry.name)
    except OSError as error:
        refused.append((str(folder), f"cannot be listed: {error}"))
        return []
    found = []
    for entry in entries:
        if is_link(entry):
            refused.append((entry.path, "reparse point (junction/symlink) not followed"))
            continue
        try:
            if entry.is_dir(follow_symlinks=False):
                found.append(entry)
        except OSError as error:
            refused.append((entry.path, f"cannot be inspected: {error}"))
    return found


def dated_leaf_folders(root: str | Path, refused: list) -> Iterator[Path]:
    """Every dated folder under ``root`` that holds no dated child folder (M1).

    A dated name marks an event folder (N1). One holding dated children is a
    group and carries no manifest. A name opening ``__`` belongs to a tool --
    a taxonomy subfolder, a parking area, ``__LOGS``, the ingest pipeline -- and
    is never walked into: nothing in it is an event of the archive. ``refused``
    collects what could not be read or was a link (T4).
    """
    for entry in _subdirectories(Path(root), refused):
        if entry.name.startswith("__"):
            continue
        folder = Path(entry.path)
        if not day_prefix(entry.name):
            yield from dated_leaf_folders(folder, refused)      # a year or a month
            continue
        dated_children = [
            child for child in _subdirectories(folder, refused)
            if day_prefix(child.name) and not child.name.startswith("__")
        ]
        if dated_children:
            yield from dated_leaf_folders(folder, refused)      # a group
        else:
            yield folder


# -- What is in a folder -----------------------------------------------------

def survey_folder(folder: Path, config: dict, refused: list) -> tuple[list[Seen], list]:
    """Every file below ``folder`` at any depth, except M2's three folders.

    Returns ``(seen, skipped)``: ``seen`` sorted by path in ordinal order (M3);
    ``skipped`` the files a row cannot represent. A link is refused (T4), not
    listed.
    """
    excluded = {taxonomy_folder(config, key) for key in EXCLUDED_KEYS}
    seen: list[Seen] = []
    skipped: list = []

    def walk(directory: Path, prefix: str) -> None:
        try:
            with os.scandir(directory) as scan:
                entries = sorted(scan, key=lambda entry: entry.name)
        except OSError as error:
            refused.append((str(directory), f"cannot be listed: {error}"))
            return
        for entry in entries:
            relative = prefix + entry.name
            if is_link(entry):
                refused.append((entry.path, "reparse point (junction/symlink) not followed"))
                continue
            try:
                if entry.is_dir(follow_symlinks=False):
                    if entry.name not in excluded:
                        walk(Path(entry.path), relative + "/")
                    continue
                info = entry.stat(follow_symlinks=False)
            except OSError as error:
                refused.append((entry.path, f"cannot be inspected: {error}"))
                continue
            if any(character in relative for character in UNREPRESENTABLE):
                skipped.append((relative, "name holds a tab or line break"))
                continue
            seen.append(Seen(relative, info.st_size, info.st_mtime_ns))

    walk(folder, "")
    seen.sort(key=lambda item: item.path)
    return seen, skipped


# -- The manifest's bytes ----------------------------------------------------

def manifest_path(folder: Path, config: dict) -> Path:
    return Path(folder) / taxonomy_folder(config, "hashes") / MANIFEST_NAME


def render(rows: list[Row]) -> str:
    """M3: header, column names, one row per file, ordinal path order, LF ends."""
    lines = [HEADER_LINE, "\t".join(COLUMNS)]
    lines.extend(
        f"{row.path}\t{row.size}\t{row.mtime_ns}\t{row.algo}\t{row.digest}"
        for row in sorted(rows, key=lambda row: row.path)
    )
    return "\n".join(lines) + "\n"


def parse(text: str) -> dict[str, Row]:
    """Rows of a manifest by path. Anything unreadable is dropped, never an error (M5)."""
    rows: dict[str, Row] = {}
    for line in text.split("\n"):
        if not line or line.startswith("#") or line.startswith(COLUMNS[0] + "\t"):
            continue
        parts = line.rstrip("\r").split("\t")
        if len(parts) != len(COLUMNS):
            continue
        try:
            rows[parts[0]] = Row(parts[0], int(parts[1]), int(parts[2]), parts[3], parts[4])
        except ValueError:
            continue
    return rows


def read_rows(folder: Path, config: dict) -> tuple[dict[str, Row], str | None]:
    """The folder's existing rows and its raw text, or ``({}, None)`` when it has none."""
    path = manifest_path(folder, config)
    try:
        text = path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return {}, None
    return parse(text), text


def row_is_trusted(row: Row | None, seen: Seen) -> bool:
    """M5: size equal and mtime equal at whole-second resolution; M4: an algo we know."""
    return (
        row is not None
        and row.algo == ALGO
        and row.size == seen.size
        and row.mtime_ns // 1_000_000_000 == seen.mtime_ns // 1_000_000_000
    )


# -- Planning and writing ----------------------------------------------------

def plan_folder(
    folder: Path,
    config: dict,
    refused: list,
    hasher: Callable[[Path], str] | None = None,
) -> Plan:
    """What the manifest of ``folder`` would be, reading and never writing.

    With no ``hasher`` this is a dry plan: stat only, so nothing is read from a
    photograph. ``to_hash`` counts the files that would be, ``text`` is None, and
    ``status`` is exact only for a folder that needs no hashing. Pass
    ``hasher=file_md5`` (the default of ``plan_and_hash``) to get the full text.
    """
    folder = Path(folder)
    seen, skipped = survey_folder(folder, config, refused)
    previous, old_text = read_rows(folder, config)
    live = {item.path for item in seen}
    dropped = sum(1 for path in previous if path not in live)
    pending = [item for item in seen if not row_is_trusted(previous.get(item.path), item)]
    reused = len(seen) - len(pending)

    rows = None
    text = None
    if hasher is not None or not pending:
        rows = [
            previous[item.path] if row_is_trusted(previous.get(item.path), item)
            else Row(item.path, item.size, item.mtime_ns, ALGO, hasher(folder / item.path))
            for item in seen
        ]
        text = render(rows)

    if old_text is None:
        status = "new"
    elif text is not None:
        status = "unchanged" if text == old_text else "changed"
    else:
        status = "changed"
    return Plan(folder, status, len(seen), reused, len(pending), dropped, text, tuple(skipped))


def plan_and_hash(folder: Path, config: dict, refused: list) -> Plan:
    """``plan_folder`` with the project's one hash (T8), for an applied run."""
    return plan_folder(folder, config, refused, hasher=file_md5)


def write_manifest(folder: Path, config: dict, text: str) -> Path:
    """Write ``text`` as the folder's manifest, replacing a previous one (M6).

    The one place a tool may replace a file: the manifest is derived from the
    files and losing the old one loses nothing. Written beside it as
    ``manifest.tsv.tmp``, flushed to disk, then swapped in -- so a reader sees
    the old manifest or the new, never half of one. Called only under
    ``--apply`` (T3).
    """
    target = manifest_path(folder, config)
    target.parent.mkdir(exist_ok=True)
    temporary = target.with_name(target.name + TEMP_SUFFIX)
    with temporary.open("wb") as handle:
        handle.write(text.encode("utf-8"))
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, target)
    return target
