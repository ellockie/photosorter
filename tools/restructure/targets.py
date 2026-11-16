"""Target resolution: which year trees a run works on, and what it refuses.
"""

import os
from pathlib import Path

from .base import (
    ALL_YEARS, YEAR_FOLDER_RE, canonicalise, extended_path,
)
from .issues import (
    REFUSED_PATHS,
)

# --------------------------------------------------------------------------
# Target resolution
# --------------------------------------------------------------------------


def report_refused(run, refused, indent=""):
    """Say what a walk would not follow, and keep it for the end of the run.

    A refused reparse point is not a failure -- refusing it is the point (T4)
    -- but it does mean a part of the target went unread, and that is
    something only a person can decide about.
    """
    for path, reason in refused:
        run.report("warn", "%sREFUSED %s: %s" % (indent, path, reason))
        run.flag(REFUSED_PATHS, path, reason)


def path_is_reparse_point(path):
    """True for a junction, symlink or mount point at ``path``.

    The canonicaliser's check takes a ``DirEntry`` from its own walk; this is
    the same test for a path handed in from outside it. It reads the reparse
    tag rather than asking ``is_symlink()``, because on Windows a **junction**
    is not a symlink: ``Path.is_symlink()`` and ``os.path.islink()`` both say
    False for one, and a junction is exactly what would be planted on a share
    to walk a run out of the tree it was pointed at.
    """
    try:
        status = os.lstat(extended_path(path))
    except OSError:
        return True  # unreadable: treat as untrusted
    tag = getattr(status, "st_reparse_tag", 0)
    if tag:
        return True
    return os.path.islink(str(path))  # non-Windows


def year_children(folder):
    """The year folders directly inside ``folder``, oldest first.

    A reparse point is never among them: a junction named "2019" is exactly
    the trick this tool must not fall for.
    """
    found = []
    try:
        with os.scandir(extended_path(folder)) as scan:
            for entry in scan:
                if not YEAR_FOLDER_RE.fullmatch(entry.name):
                    continue
                if canonicalise.is_reparse_point(entry):
                    continue
                try:
                    if entry.is_dir(follow_symlinks=False):
                        found.append(Path(folder) / entry.name)
                except OSError:
                    continue
    except OSError:
        return []
    return sorted(found, key=lambda path: path.name)


def looks_like_an_archive(folder):
    """True when ``folder`` is a year tree, sits inside one, or holds some.

    The guard against a mistyped or simply wrong path. Deliberately shallow --
    it asks where the folder sits, not what is in it -- because the point is
    to stop before the walk, not to validate the archive.
    """
    resolved = Path(os.path.abspath(str(folder)))
    if any(YEAR_FOLDER_RE.fullmatch(part) for part in resolved.parts):
        return True
    return bool(year_children(resolved))


def scan_roots(target, report):
    """The trees to work on: the target, or its year folders if it is a root.

    ARCHIVE_STANDARD P1 and its section 0: at an archive root only the year
    trees are governed, and a tool must not descend into "____INGEST_PIPELINE"
    or "____TO_SORT", which hold files still in flight.
    """
    if YEAR_FOLDER_RE.fullmatch(target.name):
        return [target]
    years = year_children(target)
    if not years:
        return [target]
    report(
        "dim",
        "Archive root: restricted to its %d year tree(s) -- %s"
        % (len(years), ", ".join(path.name for path in years)),
    )
    return years


def years_to_run(target, report):
    r"""``(year_trees, error_message)``: what ``--year ALL`` covers (PS-6).

    The root is read for the years it actually holds rather than a range being
    guessed, so a gap year costs nothing and a year added since the last run is
    picked up without being named. Each of them is then a run of its own -- its
    own journal, its own summary -- exactly as if it had been asked for by
    number, because a year is what every step is scoped to and what the
    canonicaliser journals against. Each year's journals go to its own
    ``<year>\__LOGS`` (J1), so no two years can ever share a file.

    A year folder named directly is its own only year: ``--year ALL`` on
    ``...\\2024`` is that one tree, not a reason to climb back out to the root.
    """
    if YEAR_FOLDER_RE.fullmatch(target.name):
        return [target], None
    years = year_children(target)
    if not years:
        return None, (
            "--year ALL needs an archive root -- a folder holding year "
            "folders -- and %s holds none.\nNothing was touched. Name the "
            "root, or a single year with --year YYYY." % target
        )
    report(
        "bold",
        "--year ALL: %d year tree(s) to run, oldest first -- %s"
        % (len(years), ", ".join(path.name for path in years)),
    )
    return years, None


def resolve_run_target(args, report):
    """``(target, error_message)``: the folder to work on, fully checked.

    Every check that can refuse a run happens here, before any step is
    entered, so a bad target costs nothing and a good one is resolved once.
    """
    if args.target:
        target = Path(args.target)
        # An explicit --year alongside an explicitly named root is how a
        # backup archive gets addressed: "\\NAS\PhotoBackup --year 2024".
        # "--year ALL" names no one tree, so it never descends: the target
        # stays the root, and ``years_to_run`` opens it up afterwards.
        if (
            args.year_given
            and args.year != ALL_YEARS
            and (target / str(args.year)).is_dir()
        ):
            target = target / str(args.year)
    elif args.year == ALL_YEARS:
        target = Path(canonicalise.configured_root_folder())
    else:
        target = Path(canonicalise.configured_root_folder()) / str(args.year)

    if not target.is_dir():
        return None, "Target is not a folder: %s" % target

    if path_is_reparse_point(target):
        return None, "Target is a reparse point (junction/symlink): %s" % target

    if not looks_like_an_archive(target) and not args.force_target:
        return None, (
            "%s does not look like an archive: it is not a year folder, it is "
            "not inside one, and it holds none.\nNothing was touched. Check "
            "the path, or pass --force-target if this really is the tree you "
            "mean." % target
        )

    if canonicalise.drive_is_network(target):
        report("dim", "Target is on a network location.")
    return canonicalise.resolve_target(target, args.keep_drive_letter, report), None
