"""Step 3 -- open each ``__TO_SPLIT__`` folder in the grouper GUI, one at a time,
counting what goes in and what comes back (T9).
"""

import os
import subprocess
from pathlib import Path

from .base import (
    FAILED, TO_SPLIT_MARKER, canonicalise, extended_path, grouper, inside, parking, path_key,
)
from .console import (
    frame, line,
)
from .issues import (
    FILES_LOST, GROUPER_FAILURES, PASSED_OVER,
)
from .targets import (
    path_is_reparse_point, report_refused,
)

# --------------------------------------------------------------------------
# Step 3 -- group the __TO_SPLIT__ folders
# --------------------------------------------------------------------------


def find_to_split_folders(run):
    """Every folder still carrying the marker, oldest day first.

    The walk is the canonicaliser's: bottom-up, never leaving the tree it
    started in, never following a reparse point, reporting each one refused.
    """
    found, refused = [], []
    for tree in run.trees:
        root_key = path_key(tree)
        for directory, _files in canonicalise.walk_bottom_up(tree, root_key, refused):
            if (
                TO_SPLIT_MARKER in directory.name
                and not parking.is_inside_parking_area(directory)
            ):
                found.append(directory)
    report_refused(run, refused)
    # Alphabetical is oldest-day-first, because every name opens with
    # "YYYY-MM-DD", and it is the order Explorer shows -- so it is always
    # obvious which folder the GUI is on and which are still to come.
    # Case-insensitive, to match Windows' own collation.
    found.sort(key=lambda path: str(path).lower())
    return found


def top_level_media(folder, settings):
    """``(images, videos)`` sitting directly in ``folder``; None if unreadable.

    Read off the top level and nowhere else, because that is exactly what the
    grouper GUI puts in front of the reviewer -- a thumbnail grid of the
    folder's own images and videos. It deliberately does **not** trust the
    ``i``/``v`` in the folder's name: the canonicaliser's ``folder_media``
    falls back to counting the whole subtree when the top level is bare, so a
    day whose every file sits in a subfolder is named
    ``__TO_SPLIT__(v=3)`` while having nothing to show at all.

    Subfolders are skipped rather than descended for the same reason, and a
    reparse point is skipped rather than followed.
    """
    names = []
    try:
        with os.scandir(extended_path(folder)) as scan:
            for entry in scan:
                if canonicalise.is_reparse_point(entry):
                    continue
                try:
                    if entry.is_dir(follow_symlinks=False):
                        continue
                except OSError:
                    continue
                names.append(entry.name)
    except OSError:
        return None
    return canonicalise.grouping.count_media(
        names, settings.image_exts, settings.video_exts, settings.preview_exts
    )


def partition_groupable(folders, run):
    """Split marked folders into the ones worth opening and the ones that are not.

    Returns ``(groupable, passed_over)`` -- ``[(folder, images, videos)]`` and
    ``[(folder, reason)]``.

    A folder can carry the marker and still have nothing for the GUI to do.
    The grouper was emptied into sub-events on an earlier pass; the day's files
    all sit in "__RAW" or a legacy "__VIDEOS"; the folder holds nothing at all
    and step 1 has not parked it, because it was skipped or because there is no
    level above it allowed to hold a parking area (H2). Opening any of those
    puts an empty grid in front of the reviewer and waits for them to close it,
    which on a batch of ninety is the difference between a job and an
    afternoon.

    **Images and videos both count.** The grouper's own README describes its
    grid as "every image and video as a thumbnail", and the ``v`` half of the
    count bracket exists because videos are part of the review job -- so a
    video-only day at the top level is real work, not an empty window.
    """
    groupable, passed_over = [], []
    for folder in folders:
        counts = top_level_media(folder, run.grouping_settings)
        if counts is None:
            passed_over.append((folder, "cannot be listed"))
            continue
        images, videos = counts
        if images == 0 and videos == 0 and not run.open_all:
            passed_over.append((folder, "no image or video at its top level"))
            continue
        groupable.append((folder, images, videos))
    return groupable, passed_over


def report_passed_over(run, passed_over):
    """Say what was left unopened, and why, rather than dropping it silently."""
    if not passed_over:
        return
    run.report(
        "warn",
        "%d marked folder(s) have nothing for the grouper to show:" % len(passed_over),
    )
    for folder, reason in passed_over:
        run.report("dim", "    %s  (%s)" % (folder.name, reason))
        run.flag(PASSED_OVER, folder, reason)
    run.report(
        "dim",
        "    The GUI shows a folder's top level only. "
        "Pass --open-all to open these anyway.",
    )


def grouper_paths(run):
    """``(python_exe, project_path)``, or None with the reason reported."""
    settings = canonicalise._config().get("screenshot_grouping", {})
    install = grouper.grouper_install(settings)
    if install is None:
        run.report(
            "warn",
            "The grouper is not installed on this machine "
            "(screenshot_grouping.python = %r, .project_path = %r in "
            "config.json)."
            % (settings.get("python", ""), settings.get("project_path", "")),
        )
        return None
    python_exe, project_path = install
    if not run.allow_network_tool:
        for path in (python_exe, project_path):
            if canonicalise.drive_is_network(path):
                run.report(
                    FAILED,
                    "The grouper lives on a network location (%s). An "
                    "executable on a share can be replaced between one "
                    "folder and the next, so it is not run from there."
                    "\nPass --allow-network-tool if that share is yours "
                    "and you trust it." % path,
                )
                return None
    return python_exe, project_path


# How many of the files a window took away are named in the alarm before the
# list is cut off. Enough to recognise the shot; short enough that the frame is
# still readable, with the count of the rest after it.
VANISHED_TO_NAME = 12


def census_classifier(run):
    """``kind(name)`` for the census: media, sidecar, or anything else.

    Both readings come off the project's own definitions rather than a list
    spelled here (T8): ``count_media`` for what an image or a video is, and
    ``companion_subject_name`` over every companion extension there is --
    "._exif", the ".THM.jpg"/".lrv" previews, the ".OCR.txt" -- for what is a
    companion of something. X6 makes all of those sidecars, and the census
    counts them as one number because they are lost the same way.

    Media is asked first only because it is the cheaper question. The two
    cannot both be true: ``count_media`` already excludes previews (X7), and no
    companion extension is in the image or video sets.
    """
    settings = run.grouping_settings
    companion_exts = set(
        canonicalise.grouping.companion_extension_spellings(canonicalise._config())
    )

    def kind(name):
        images, videos = canonicalise.grouping.count_media(
            [name], settings.image_exts, settings.video_exts, settings.preview_exts
        )
        if images or videos:
            return grouper.MEDIA
        if canonicalise.grouping.companion_subject_name(name, companion_exts) is not None:
            return grouper.SIDECAR
        return grouper.OTHER

    return kind


class WindowCensus:
    """The count taken around each grouper window, and the one it is against.

    Scoped to the folder's **parent**, because splitting a day is allowed to
    consume the folder the window was opened on -- the grouper writes the
    sub-events as siblings and takes the original away. A count scoped to the
    folder would read zero after every successful split.

    The count taken when a window closes is kept and reused as the opening
    count of the next window in the same parent, which is not merely half the
    walking: it means the two counts also bracket the gap between windows,
    where this tool does nothing but write a journal line outside the scope.
    A different parent starts a fresh count.
    """

    def __init__(self, run):
        self.run = run
        self.classify = census_classifier(run)
        self.scope = None
        self.census = None

    def take(self, scope):
        # The canonicaliser is passed as the path library: its extended_path
        # is what keeps a deep tree from coming back short (T6) and its
        # is_reparse_point is what stops the count crossing a junction (T4),
        # both exactly as every other walk in this tool does it.
        return grouper.folder_census(scope, self.classify, paths=canonicalise)

    def scope_for(self, folder):
        """The folder's parent -- unless that is outside the target.

        This tool reads nothing outside what it was pointed at, and a marked
        folder that *is* a tree root has no parent it is allowed to count.
        There the folder itself is the scope, and a window that splits its
        contents out into siblings has moved them out of the target: a loss
        from where this run is standing, and reported as one.
        """
        scope = grouper.census_scope(folder)
        if any(inside(path_key(tree), scope) for tree in self.run.trees):
            return scope
        return Path(folder)

    def before(self, folder):
        """``(scope, census)`` as things stand before this window opens."""
        scope = self.scope_for(folder)
        if self.scope is None or path_key(self.scope) != path_key(scope):
            self.scope = scope
            self.census = self.take(scope)
        return scope, self.census

    def after(self, scope):
        """The count once the window has closed. Kept for the next one."""
        self.scope = scope
        self.census = self.take(scope)
        return self.census


def report_census(run, scope, census, which):
    """One reading, in the four totals a window must not lower.

    All four on the line, every time, rather than only the one that broke: the
    line before the window is the only place the reader can see what was there
    to lose, and it is written before anybody knows whether anything will.
    """
    run.report(
        "dim",
        "    %-8s %d file(s), %d media, %d sidecar(s), %s byte(s) below %s"
        % (which + ":", census.files, census.media, census.sidecars,
           format(census.bytes, ","), scope.name),
    )
    for path in census.unreadable:
        # Said every time, not only when something goes missing: a count that
        # skipped a junction is not evidence, and the moment to know that is
        # before the window opens rather than after the alarm.
        run.report("warn", "    ! not counted: %s" % path)


def report_lost_files(run, loss):
    """The alarm. A file is gone and nothing else in this run matters now.

    Printed in a heavy red frame with the right edge left open, so the paths
    in it can be copied whole -- they are the actionable half, and the names
    in the "vanished" list are about to stop existing anywhere at all: the
    file is already gone, and steps 4 to 8 would rewrite the folder names that
    are the last record of where it was.
    """
    lines = [
        line(FAILED, "A grouper window gave back fewer files than it was handed."),
        line("dim", ""),
        line(FAILED, "  folder opened:  %s" % loss.folder),
        line(FAILED, "  counted below:  %s" % loss.scope),
    ]
    for text in loss.losses:
        lines.append(line(FAILED, "  %s" % text))
    if loss.vanished:
        lines.append(line("dim", ""))
        lines.append(
            line("warn", "  no longer accounted for "
                         "(size, and the name it had BEFORE the window opened):")
        )
        for size, name in loss.vanished[:VANISHED_TO_NAME]:
            lines.append(line("warn", "    %12s B  %s"
                              % (format(size, ","), name)))
        if len(loss.vanished) > VANISHED_TO_NAME:
            lines.append(
                line("warn", "    ... and %d more"
                             % (len(loss.vanished) - VANISHED_TO_NAME))
            )
    for path in tuple(loss.before.unreadable) + tuple(loss.after.unreadable):
        lines.append(line("warn", "  ! not counted either time: %s" % path))
    lines.append(line("dim", ""))
    lines.append(
        line(FAILED, "  Nothing further was opened and no later step ran.")
    )
    lines.append(
        line(FAILED, "  Recover the file(s) from a backup or from Dropbox "
                     "version history")
    )
    lines.append(
        line(FAILED, "  before anything else is allowed to touch this tree.")
    )
    print()
    frame("FILES WENT MISSING", lines, FAILED, run.colour, heavy=True, closed=False)


def still_safe_to_open(folder, run):
    """``None`` when the folder may be opened, otherwise why it may not.

    Re-checked immediately before each launch: the previous window in this
    same batch may have renamed the folder or split it away entirely, and a
    tree that was clean when it was scanned may not still be by the time the
    hundredth window closes.
    """
    if not any(inside(path_key(tree), folder) for tree in run.trees):
        return "no longer inside the target tree"
    if not folder.is_dir():
        return "no longer under that name (renamed or split by an earlier window)"
    if path_is_reparse_point(folder):
        return "reparse point (junction/symlink) not followed"
    # Asked again here, not just when the batch was planned: splitting a day
    # moves its files down into the sub-event folders, so a folder that had a
    # gridful when it was counted can have an empty top level by the time the
    # batch reaches it.
    if not run.open_all and top_level_media(folder, run.grouping_settings) == (0, 0):
        return "nothing left at its top level for the grouper to show"
    return None


def step_group(run):
    """Open the grouper on each marked folder, one at a time, counting each.

    A folder the GUI failed on is counted and the batch carries on: one bad
    folder must not cost the reviewer the other ninety.

    A folder the GUI *lost a file from* ends the run on the spot. Every window
    is bracketed by a count over the folder's parent -- files, media, sidecars
    and bytes -- journalled both times, and any of the four coming back lower
    returns 2, which is what this tool means by "stopped", so steps 4 to 8
    never run. They would rewrite the names that are the last record of what
    the missing file was called.
    """
    marked = find_to_split_folders(run)
    if not marked:
        run.report(
            "ok", "No folder carries the %s marker; nothing to group." % TO_SPLIT_MARKER
        )
        return 0

    counted, passed_over = partition_groupable(marked, run)
    report_passed_over(run, passed_over)
    for folder, reason in passed_over:
        run.journal.write("group_passed_over", folder=str(folder), reason=reason)

    if not counted:
        run.report(
            "ok",
            "\nNothing to group: all %d marked folder(s) have an "
            "empty top level." % len(marked),
        )
        return 0

    folders = [folder for folder, _images, _videos in counted]
    top_level = {
        path_key(folder): (images, videos) for folder, images, videos in counted
    }

    if run.max_folders and len(folders) > run.max_folders:
        run.report(
            "warn",
            "%d folder(s) carry the marker; limiting this run "
            "to the first %d (--max-folders / "
            "screenshot_grouping.max_folders). The rest stay "
            "marked and come up on the next run." % (len(folders), run.max_folders),
        )
        folders = folders[: run.max_folders]

    run.report("bold", "\n%d folder(s) to group:" % len(folders))
    for folder in folders:
        images, videos = top_level[path_key(folder)]
        run.report(
            "dim",
            "    %s  [%d image(s), %d video(s) at the top level]"
            % (folder, images, videos),
        )

    if not run.apply:
        run.report(
            "ok", "\nDry run: the grouper was not opened. " "Re-run with --apply."
        )
        return 1

    install = grouper_paths(run)
    if install is None:
        return 2
    python_exe, project_path = install

    if not run.confirm(
        "Open the grouper on %d folder(s) under\n    %s" % (len(folders), run.target)
    ):
        run.report("warn", "Not confirmed; nothing was opened.")
        return 2

    opened = failures = skipped = 0
    census = WindowCensus(run)
    for number, folder in enumerate(folders, start=1):
        reason = still_safe_to_open(folder, run)
        if reason is not None:
            run.report(
                "dim",
                "[%d/%d] skipping %s: %s" % (number, len(folders), folder.name, reason),
            )
            run.journal.write("group_skipped", folder=str(folder), reason=reason)
            skipped += 1
            continue

        run.report("bold", "[%d/%d] %s" % (number, len(folders), folder.name))
        scope, before = census.before(folder)
        report_census(run, scope, before, "before")
        run.journal.write(
            "group_opened",
            folder=str(folder),
            scope=str(scope),
            before=grouper.census_record(before),
        )
        try:
            result = grouper.run_grouper(python_exe, project_path, folder)
        except OSError as error:
            # The window never opened, so nothing below the scope can have
            # moved and the opening count still stands for the next folder.
            run.report(FAILED, "    ! could not launch the grouper: %s" % error)
            run.flag(GROUPER_FAILURES, folder, "could not launch: %s" % error)
            run.journal.write("group_failed", folder=str(folder), error=str(error))
            failures += 1
            continue

        # Counted before the exit code is even looked at: a window that
        # crashed after destroying a file has still destroyed it, and that is
        # the finding that decides what happens next.
        after = census.after(scope)
        report_census(run, scope, after, "after")
        run.journal.write(
            "group_closed",
            folder=str(folder),
            scope=str(scope),
            before=grouper.census_record(before),
            after=grouper.census_record(after),
            exit_code=result.returncode,
        )
        try:
            grouper.guard_grouper_window(folder, before, after)
        except grouper.GrouperLostFiles as loss:
            run.journal.write(
                "group_lost_files",
                folder=str(folder),
                scope=str(scope),
                before=grouper.census_record(before),
                after=grouper.census_record(after),
                losses=loss.losses,
                vanished=[{"bytes": size, "name": name}
                          for size, name in loss.vanished],
            )
            report_lost_files(run, loss)
            run.flag(FILES_LOST, folder, "; ".join(loss.losses))
            for size, name in loss.vanished[:VANISHED_TO_NAME]:
                # By name and not as a path: the path it had is gone, and
                # joining the old name onto the scope would print a location
                # the file was never at.
                run.flag(FILES_LOST, name,
                         "%s byte(s), last seen somewhere below %s"
                         % (format(size, ","), scope))
            # 2 is what this tool means by "stopped": the run loop prints
            # "stopping here" and steps 4 to 8 never run. That is the point --
            # every one of them rewrites names, and the names are the last
            # record of what the missing file was and where it sat.
            return 2

        if result.returncode != 0:
            # The bare exit code says nothing about what went wrong -- the
            # grouper's own message only reaches its stderr.
            run.report(FAILED, "    ! grouper exited with code %d" % result.returncode)
            run.flag(
                GROUPER_FAILURES,
                folder,
                "the grouper exited with code %d" % result.returncode,
            )
            run.report(
                "dim",
                "      command: %s"
                % subprocess.list2cmdline(
                    grouper.grouper_command(python_exe, project_path, folder)
                ),
            )
            for line in grouper.stderr_tail(result.stderr):
                run.report("dim", "      %s" % line, speaker=False)
            run.journal.write(
                "group_failed", folder=str(folder), exit_code=result.returncode
            )
            failures += 1
            continue
        opened += 1

    run.report(
        "bold",
        "\n%d folder(s) grouped, %d skipped, %d failure(s)."
        % (opened, skipped, failures),
    )
    return 1 if failures else 0
