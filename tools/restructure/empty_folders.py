"""Steps 1 and 5, second half -- park every dated folder that holds no file (H4).
"""

import os
from pathlib import Path

from .base import (
    FAILED, canonicalise, extended_path, parking, path_key,
)
from .console import (
    move_pair,
)
from .issues import (
    PARK_FAILURES,
)
from .targets import (
    report_refused,
)
from .reconcile_step import (
    archive_mover, dated_folders,
)

# --------------------------------------------------------------------------
# Steps 1 and 5 -- park every dated folder that holds no file
# --------------------------------------------------------------------------
#
# H4: an "__EMPTY_SUBFOLDERS" is where a day folder emptied of every file goes,
# "parked rather than offered to a grouper". The canonicaliser is what notices
# a folder holds nothing -- it writes the "(EMPTY)" bracket on it -- and until
# now that was the whole of what happened: the folder kept its place in the
# month, was counted among the day's work, and was passed over by step 3 one
# folder at a time, every run, for good.
#
# So the park happens where the notice does, in the same step.
#
# Empty means NO FILES, anywhere below it. Folders below it are not files and
# do not keep it out: a day drained down to a hollow "__RAW" and "__EXIF" is a
# day with nothing in it, which is why the canonicaliser writes "(f=2_EMPTY)"
# on that one rather than a count. The shells travel with it, so what it still
# says about itself survives the move.
#
# What the folder is CALLED decides nothing. Every dated folder is a candidate
# -- marked, placeholdered, or named by a person -- because H4 is about what a
# folder holds, and a name that no longer describes anything is not a reason to
# leave it in the month. Nothing is lost either way: H3 parks a folder under
# its own name, so the record of the day and what it was called goes with it.
#
# The disk is the evidence, never the name: a bracket says what some earlier
# run found, and re-reading is also what lets a dry run show the parks before
# any "(EMPTY)" has been written.


def folder_holds_no_files(folder, run):
    """True when nothing anywhere below ``folder`` is a file; None if unsure.

    The canonicaliser's walk, so a reparse point is refused here exactly as it
    is everywhere else (T4) -- and a folder hiding one is ``None`` rather than
    empty, because what a junction leads to is not something this may look at
    and so not something it may call nothing.

    Every dated folder in the archive is asked this, so the top level is read
    first and on its own: a day with photographs in it answers in one
    ``scandir``, and only a folder that might really be empty is walked to the
    bottom. Over a share that is the difference between one pass and two.
    """
    try:
        with os.scandir(extended_path(folder)) as entries:
            for entry in entries:
                if not entry.is_dir(follow_symlinks=False):
                    return False
    except OSError as error:
        run.report("warn", "  ! %s cannot be listed: %s" % (folder, error))
        return None

    # M9: a hash manifest is a record about the event, not a file of it, so a
    # folder holding nothing else is still empty -- and its "__HASHES" travels
    # with it into the parking area, like any other subfolder.
    bookkeeping = run.grouping_settings.bookkeeping_dirs
    refused = []
    for directory, files in canonicalise.walk_bottom_up(
        folder, path_key(folder), refused
    ):
        if files and Path(directory).name.casefold() not in bookkeeping:
            return False
    if refused:
        report_refused(run, refused, indent="  ")
        return None
    return True


def park_empty_dated_folders(run):
    """Move every dated folder holding no file into its level's parking area (H2/H4).

    Deepest first, and a folder still holding a dated child is left alone this
    run: parking its children is what makes it a leaf, and a leaf is what the
    next pass may park (H8 settles the two in that order). The guard is read
    before anything moves, so one run never both empties a group and parks it.
    """
    candidates = [
        folder for folder in dated_folders(run) if not parking.holds_dated_child(folder)
    ]
    candidates.sort(key=lambda path: (len(path.parts), str(path).lower()), reverse=True)

    # Only the applying half of ``archive_mover``: a park a dry run planned is
    # collected on its own below rather than in ``run.planned``, so the
    # reconcile step's "N file(s) to move" goes on counting files.
    move = archive_mover(run) if run.apply else None
    reserved = set()
    parked = errors = 0
    planned = []
    for folder in candidates:
        empty = folder_holds_no_files(folder, run)
        if empty is None:
            errors += 1
            run.report(
                FAILED,
                "  ! left %s: cannot read all of it, so it "
                "cannot be called empty" % folder,
            )
            continue
        if not empty:
            continue
        area = parking.parking_area_for(folder)
        if area is None:
            errors += 1
            run.report(
                "warn",
                "  ! left %s: no month folder or group above it "
                "to park it in (H2)" % folder,
            )
            run.non_compliant.append(
                (folder, "empty, but nothing above it may hold a parking area (H2)")
            )
            continue
        # A name already parked gains "_2", "_3" ... which is exactly the
        # discriminator N10a allows on an EMPTY name: two days emptied out of
        # one month keep both records rather than one overwriting the other.
        target = parking.free_versioned_name(area, folder.name, reserved)
        if not run.apply:
            planned.append((folder, target))
            run.report("dim", move_pair(folder, target))
            continue
        try:
            move(folder, target)
        except Exception as error:
            errors += 1
            run.report(FAILED, "  ! could not park empty %s: %s" % (folder, error))
            run.flag(PARK_FAILURES, folder, str(error))
            continue
        parked += 1
        run.journal.write("empty_folder_parked", folder=str(folder), target=str(target))
        run.report(
            "ok",
            "  * parked empty %s in %s"
            % (folder.name, parking.EMPTY_SUBFOLDERS_FOLDER),
        )

    if planned:
        run.planned_parkings.extend(planned)
        run.report(
            "bold",
            "\n%d empty folder(s) to park in %s. Nothing was "
            "changed. Re-run with --apply."
            % (len(planned), parking.EMPTY_SUBFOLDERS_FOLDER),
        )
    elif parked or errors:
        run.report(
            "bold",
            "\nParked %d empty folder(s)%s."
            % (parked, " with %d error(s)" % errors if errors else ""),
        )
    if parked or errors:
        run.journal.write("park_empty", parked=parked, errors=errors)
    if errors:
        return 1
    return 1 if planned else 0
