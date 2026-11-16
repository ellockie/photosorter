"""The file primitives every stage moves things with: retrying, no-replace, and
never silently deleting (T1, T2).

``tests/conftest.py`` wraps ``safe_move``, ``safe_rename`` and ``safe_delete`` in every
module that binds them, so no test can touch the real archive.
"""

import os
import shutil
import time
from pathlib import Path

from src.core.config import (
    DEFAULT_RETRY_ATTEMPTS, DEFAULT_RETRY_DELAY_SECONDS,
)

def measure_folder(folder: Path) -> dict:
    """File count and total bytes for a folder tree, without reading content.

    The cheap half of a safety check. Checksumming a protected folder would
    mean reading files the pipeline is forbidden to read, and would cost the
    same as hashing the archive; a stat-only tally still catches the failure
    that matters -- the pipeline having deleted or truncated something in
    there -- for a rounding error's worth of time.
    """
    files, total = 0, 0
    if not folder.exists():
        return {"files": 0, "bytes": 0, "exists": False}
    for path in folder.rglob("*"):
        try:
            if not path.is_file():
                continue
            total += path.stat().st_size
        except OSError:
            continue
        files += 1
    return {"files": files, "bytes": total, "exists": True}


# Re-exported, not defined: ``src.utils.checksums`` is the one implementation
# (T8), and every ``from src.core import file_md5`` in the pipeline keeps
# reading it from here.


def with_retry(operation, attempts=DEFAULT_RETRY_ATTEMPTS, delay_seconds=DEFAULT_RETRY_DELAY_SECONDS):
    last_error = None
    for attempt in range(attempts):
        try:
            return operation()
        except OSError as error:
            last_error = error
            if attempt == attempts - 1:
                break
            time.sleep(delay_seconds * (attempt + 1))
    raise last_error


def same_file(source, target) -> bool:
    """True when two names are one file -- which is what a case-only rename is.

    Windows' filesystem is case-insensitive, so ``target.exists()`` is true for
    a rename that changes only the case of a name ("._EXIF" onto "._exif").
    That is not a collision to refuse; it is the file itself.
    """
    try:
        return os.path.samefile(str(source), str(target))
    except OSError:
        return False


def safe_move(source: str | Path, destination: str | Path, attempts=DEFAULT_RETRY_ATTEMPTS,
              delay_seconds=DEFAULT_RETRY_DELAY_SECONDS) -> Path:
    source = Path(source)
    destination = Path(destination)

    def operation():
        destination.parent.mkdir(parents=True, exist_ok=True)
        # T2, rename never replace. shutil.move keeps that promise only within
        # one volume, where it delegates to os.rename and Windows raises on a
        # collision. Across volumes -- the Dropbox intake on one disk, the
        # archive on another -- it falls back to copy2 plus unlink, which
        # overwrites whatever is already sitting on that name, silently. So
        # the collision is refused here instead, on every path.
        if destination.exists() and not same_file(source, destination):
            raise FileExistsError(
                "%s already exists; not moved onto (T2)" % destination)
        return Path(shutil.move(str(source), str(destination)))

    return with_retry(operation, attempts, delay_seconds)


def safe_rename(source: str | Path, destination: str | Path, attempts=DEFAULT_RETRY_ATTEMPTS,
                delay_seconds=DEFAULT_RETRY_DELAY_SECONDS) -> Path:
    source = Path(source)
    destination = Path(destination)

    def operation():
        destination.parent.mkdir(parents=True, exist_ok=True)
        source.rename(destination)
        return destination

    return with_retry(operation, attempts, delay_seconds)


def safe_delete(path: str | Path, attempts=DEFAULT_RETRY_ATTEMPTS,
                delay_seconds=DEFAULT_RETRY_DELAY_SECONDS) -> None:
    path = Path(path)

    def operation():
        if path.is_dir():
            shutil.rmtree(path)
        elif path.exists():
            path.unlink()

    return with_retry(operation, attempts, delay_seconds)
