"""Step 6 -- mark and time the groups (section 3 of the standard).
"""

import datetime
import os
from pathlib import Path
from typing import NamedTuple

from .base import (
    FAILED, canonicalise, extended_path, parking, path_key, taxonomy,
)
from .console import (
    move_pair,
)
from .issues import (
    AWAITING_A_NAME, RENAME_FAILURES,
)
from .targets import (
    report_refused,
)
from .grouping_step import (
    top_level_media,
)
from .reconcile_step import (
    dated_folders,
)

# --------------------------------------------------------------------------
# Step 6 -- mark and time the groups
# --------------------------------------------------------------------------
#
# Section 3: a dated folder holding dated children carries "___GROUP___[ ... ]"
# after its start stamp (C1), one that holds none carries no marker (C2), and a
# group states both ends of its span -- the start opening the name and the end
# closing it (C6) -- both read off the subtree and rewritten whenever it
# changes (C11).
#
# The start is retimed whole, date included (C5, C11): it is read off the
# earliest dated folder beneath the group -- a name, never a file's timestamp,
# so N6's refusal to derive a date from contents is not what is happening here
# -- and the time off the earliest capture. A group whose earliest child moved
# to the day before simply says so.
#
# An undated folder holding dated children is a group nobody stamped (C1a):
# "Powrot" beside a trip's days. It is given the start stamp and span its
# children state, and its name becomes the description. Special folders --
# anything "_"-prefixed, a parking area, a taxonomy or legacy container -- are
# never promoted; they are not events.
#
# What this step will NOT do, and why:
#
#   * It never moves media out of a group (C4) and never moves a group between
#     month folders (C12). A retimed start that crosses into another month
#     leaves the group where it is, stating its true start; step 8 then offers
#     the move under --apply and a prompt. Both rules are settled; both belong
#     to the fixing tool.
#
# So this is the implemented half of section 3: the marker and the two stamps.


def dated_children(folder, refused):
    """The direct dated child folders of ``folder``, or None if unreadable.

    The same two refusals every walk here makes (T4): a reparse point is never
    followed, and anything that cannot be inspected is reported rather than
    assumed to be a file.
    """
    try:
        with os.scandir(extended_path(folder)) as scan:
            entries = sorted(scan, key=lambda entry: entry.name)
    except OSError as error:
        refused.append((str(folder), "cannot be listed: %s" % error))
        return None
    children = []
    for entry in entries:
        if canonicalise.is_reparse_point(entry):
            refused.append(
                (entry.path, "reparse point (junction/symlink) not followed")
            )
            continue
        try:
            if not entry.is_dir(follow_symlinks=False):
                continue
        except OSError as error:
            refused.append((entry.path, "cannot be inspected: %s" % error))
            continue
        if canonicalise.stamps.day_prefix(entry.name):
            children.append(Path(folder) / entry.name)
    return children


class Subtree(NamedTuple):
    """What a group's name is computed from: the two capture ends and the two days."""

    earliest: object  # datetime, or None when nothing under it is stamped
    latest: object  # datetime, likewise
    last_day: str | None  # "YYYY-MM-DD" of the last dated folder beneath it
    first_day: str | None = None  # "YYYY-MM-DD" of the first, likewise


def read_subtree(folder, refused):
    """Walk ``folder`` once for everything its name depends on.

    The capture ends come off **filenames**, never off the filesystem's own
    timestamps: every file in the archive carries its capture time in its name
    (F1), where a copy's mtime says only when it was copied. An unstamped file
    is ignored rather than guessed at, which is why either end can be None.

    The first and last days come off the **dated folders** beneath it, at any
    depth, rather than off the capture times. Two reasons, and they are the same
    reason twice: a day folder's date already has the day boundary applied
    (N7), so a night running past midnight is one day and not two, and a nested
    group's own span may be stale on the way in -- the run that fixes it is
    this one. Reading the days themselves is immune to both.
    """
    stamps = canonicalise.stamps
    grouping = canonicalise.grouping
    root_key = path_key(folder)
    names, days = [], []
    config = canonicalise._config()
    geolocations = taxonomy.taxonomy_folder(config, "geolocations").casefold()
    for directory, files in canonicalise.walk_bottom_up(folder, root_key, refused):
        if parking.is_parking_area(directory.name) or parking.is_inside_parking_area(
            directory
        ):
            continue
        if any(part.casefold() == geolocations for part in directory.relative_to(folder).parts):
            continue  # C3a: a track never determines the photography's span.
        names.extend(path.name for path in files)
        if path_key(directory) == root_key:
            continue
        day = stamps.day_prefix(directory.name)
        if day:
            days.append(day)
    dating = grouping.select_media(
        names, *grouping.extension_sets(config), grouping.preview_extensions(config)
    ) or grouping.select_sidecars(names, grouping.sidecar_extensions(config))
    return Subtree(
        grouping.earliest_capture_time(dating),
        grouping.latest_capture_time(dating),
        max(days) if days else None,
        min(days) if days else None,
    )


def placeholder_tail(name, config):
    """The marker a tool left on ``name`` saying the day is unfinished, or None.

    ``__TO_SPLIT__`` means the day still has to be split, ``__TO_LABEL__`` that
    it still has to be named, and " - 1. ######" is what folder-sorting wrote
    before either existed. None of the three is a description, and the first of
    them is load-bearing: step 3 opens the grouper on exactly those folders.
    """
    grouping = canonicalise.grouping
    for marker in (grouping.TO_SPLIT_MARKER, grouping.TO_LABEL_MARKER):
        if grouping.LABEL_SEPARATOR + marker in name:
            return marker
    suffix = grouping.date_folder_suffix(config)
    return suffix if name.endswith(suffix) else None


def description_to_keep(name, config):
    """What a folder about to be renamed should still be called, or None.

    A person's claim on the name and nothing else: a group's existing
    description, which survives every rewrite of the stamps (C11, T7), or the
    label on a folder somebody named before it ever held children, which is the
    same claim written before the marker existed. A tool's placeholder is not a
    name -- ``__TO_SPLIT__(i=79)`` is a count and ``__TO_LABEL__`` is a request
    -- and comes back as None.

    Which of those shapes a name is, and what each one means, is
    ``grouping_names``' question, not this tool's (T8).
    """
    return canonicalise.grouping.folder_description(
        name, canonicalise.grouping.date_folder_suffix(config)
    )


def description_for_group(folder, children, config):
    """What a group is to be called, and where that name came from.

    Returns ``(description, source)`` with ``source`` one of ``"kept"``,
    ``"agreed"`` or ``"unnamed"``, so the step can say what it did rather than
    only what it wrote.

    Three sources, in order of authority:

      1. **a person.** The group's own description, or the label it carried
         before it had children. Never overwritten, never re-derived (T7).
      2. **agreement among its children.** When every dated child carries the
         same description, the group is about that thing and saying so invents
         nothing -- see ``grouping_names.shared_child_description``.
      3. **nobody.** ``__TO_LABEL__`` (N11), which is a question addressed to a
         person, not an answer. It is deliberately not sticky: a group marked
         this way is re-asked on every run, so it picks up a name the moment
         its children agree on one or somebody types one in.

    The alternative to (3) is the bare marker this step used to leave --
    ``___GROUP___[]`` and nothing in it -- which says the same thing by saying
    nothing, and reads in Explorer as a folder that is simply named that way. A
    group waiting for a name should look like it is waiting.
    """
    kept = description_to_keep(folder.name, config)
    if kept is not None:
        return kept, "kept"
    agreed = canonicalise.grouping.shared_child_description(
        [child.name for child in children],
        canonicalise.grouping.date_folder_suffix(config),
    )
    if agreed is not None:
        return agreed, "agreed"
    return canonicalise.grouping.TO_LABEL_MARKER, "unnamed"


def date_of(text):
    """``YYYY-MM-DD`` as a date, so a prefix can be rebuilt with its weekday (N1)."""
    return datetime.date(int(text[:4]), int(text[5:7]), int(text[8:10]))


def span_end_moment(end_day, latest):
    """The instant a span end states: the last day, at the last capture time.

    The two halves come from different places on purpose -- the day from the
    children's names, which have the day boundary already applied (N7), the
    time from the latest file anywhere in the subtree. A night that runs past
    midnight is one event, so its last shot is timed 01.20.44 inside a folder
    dated the evening before, and the span has to be able to say exactly that.
    """
    day = date_of(end_day)
    return datetime.datetime(
        day.year, day.month, day.day, latest.hour, latest.minute, latest.second
    )


def group_target_name(folder, children, run, config, refused):
    """The name section 3 wants on ``folder``, as ``(name, reason, source)``.

    ``name`` is None when the folder cannot be named, and ``reason`` says why;
    otherwise ``reason`` is None and ``source`` says where the description came
    from -- see ``description_for_group``.

    No ``children`` means the marker has to come off (C2): the folder is a leaf
    again, and a leaf carries neither marker nor span. It also loses a
    ``__TO_LABEL__`` the group carried, which was a question about a group and
    is not one this tool asks of a leaf -- N11 is read on a day folder, never
    written onto one.
    """
    stamps = canonicalise.stamps
    grouping = canonicalise.grouping
    parsed = stamps.split_dated_folder(folder.name)
    if parsed is None:
        return None, "not a dated folder", None
    base = stamps.format_day_prefix(date_of(parsed.date))

    if not children:
        description = description_to_keep(folder.name, config)
        if parsed.time:
            base += "__" + parsed.time
        return (
            base + (grouping.LABEL_SEPARATOR + description if description else ""),
            None,
            "kept",
        )

    placeholder = placeholder_tail(folder.name, config)
    if placeholder:
        # A day that has been split but still has shots of its own at the top
        # level is half-done, and the marker is how step 3 finds it again.
        # Taking it off would strand that media for good -- and gathering it
        # into a child of its own is C4, which the fixing tool will do under a
        # prompt (section 7). Reported here, not touched.
        counts = top_level_media(folder, run.grouping_settings)
        if counts is None or sum(counts) > 0:
            return (
                None,
                (
                    "still carries %s with %s at its top level: it is a "
                    "group by C1 and a day awaiting the grouper at once "
                    "-- C4, for the fixing tool"
                    % (
                        placeholder,
                        (
                            "media"
                            if counts is None
                            else "%d image(s) and %d video(s)" % counts
                        ),
                    )
                ),
                None,
            )

    start = group_start(folder, refused)
    if start.reason:
        return None, start.reason, None
    # Last, so a folder this step refuses to name is never asked what it should
    # be called -- the children are read only for a group that is getting a name.
    description, source = description_for_group(folder, children, config)
    return (
        grouping.group_name(start.base, len(children), description, start.range_end),
        None,
        source,
    )


class GroupStart(NamedTuple):
    """The two stamps a group's subtree states, or why it states none."""

    base: str | None  # the start stamp, "YYYY-MM-DD_(Ddd)__HH.MM.SS"
    range_end: str | None  # what ``stamps.format_range_end`` wrote for the end
    reason: str | None  # why there is no name to give, or None


def group_start(folder, refused):
    """Both ends of the span ``folder``'s subtree states (C5-C9, C11).

    The start **date** is the earliest dated folder beneath it, at any depth:
    a name somebody -- or the grouper -- already gave a day, with the day
    boundary applied (N7). Not the earliest file's date, because one misfiled
    stray must not drag a fortnight's trip back a year; a day folder is a claim
    about a day, a stray is not. The start **time** is the earliest capture.

    The folder's own date is not consulted at all, which is the point: a group
    whose earliest child is from the day before now says the day before (C11),
    rather than being reported forever as out of step with itself. If that day
    is in another month, the group stays where it is and says so by its name;
    moving it is C12, for step 8, under a prompt.
    """
    stamps = canonicalise.stamps
    subtree = read_subtree(folder, refused)
    if subtree.earliest is None or subtree.latest is None:
        return GroupStart(None, None, "no file under it carries a capture stamp (C5, C8)")
    if subtree.first_day is None:
        return GroupStart(None, None, "no folder under it carries a readable date")
    earliest, latest = subtree.earliest, subtree.latest
    earliest_day = "%04d-%02d-%02d" % (earliest.year, earliest.month, earliest.day)
    if earliest_day < subtree.first_day:
        # The earliest shot predates every day folder beneath it: a stray, not
        # a start. Stamping the group with it would be the lie N6 forbids.
        return GroupStart(
            None,
            None,
            "its earliest file is dated %s, before the first dated folder under "
            "it (%s) -- a stray, not a start (N6)" % (earliest_day, subtree.first_day),
        )
    base = "%s__%02d.%02d.%02d" % (
        stamps.format_day_prefix(date_of(subtree.first_day)),
        earliest.hour,
        earliest.minute,
        earliest.second,
    )
    range_end = stamps.format_range_end(
        subtree.first_day, span_end_moment(subtree.last_day, latest)
    )
    return GroupStart(base, range_end, None)


def is_special_folder(name, config):
    """True for a folder that is structure, not an event, and is never promoted.

    Anything "_"-prefixed (the taxonomy, parking areas, "___OTHER", the working
    folders of section 0), and the legacy containers step 1 migrates.
    """
    if name.startswith("_"):
        return True
    if parking.is_parking_area(name):
        return True
    legacy = {value.casefold() for value in taxonomy.legacy_container_names(config)}
    return name.casefold() in legacy


def undated_groups(run, config, refused):
    """Undated folders below month level that hold dated children (C1a).

    ``{path: [its dated children]}``. Such a folder is a group nobody stamped
    -- "Powrot", holding the last two days of a trip -- and step 6 gives it the
    stamps its children state, keeping its name as the description.

    Nothing under a special folder is looked at, and the year and month levels
    are structure, never candidates.
    """
    found = {}
    for tree in run.trees:
        root_key = path_key(tree)
        for directory, _files in canonicalise.walk_bottom_up(tree, root_key, refused):
            relative = directory.relative_to(tree).parts
            if len(relative) < 2:
                continue  # the year itself, or a month folder
            if canonicalise.stamps.day_prefix(directory.name):
                continue
            if any(is_special_folder(part, config) for part in relative[1:]):
                continue
            if parking.is_inside_parking_area(directory):
                continue
            children = dated_children(directory, refused)
            if children:
                found[directory] = children
    return found


def undated_group_target_name(folder, children, refused):
    """The name an undated grouping folder is to carry, as ``(name, reason)``.

    Its name as it stands is what a person called it, so it becomes the
    description verbatim (T7).
    """
    start = group_start(folder, refused)
    if start.reason:
        return None, start.reason
    return (
        canonicalise.grouping.group_name(
            start.base, len(children), folder.name, start.range_end
        ),
        None,
    )


def group_violations(folder, config, promoted=()):
    """What ``folder`` holds that C3 does not allow. Reported, never fixed.

    Media, loose files of any kind and taxonomy subfolders are outside the
    closed set -- with the one exception C3a admits, ``__GEOLOCATIONS``, for a
    track whose span no single dated child can hold. Nothing here is touched:
    gathering loose media into a dated child is C4, and since v1.0 that is a
    prompted action of the fixing tool (section 7), not of this pass.
    """
    stamps = canonicalise.stamps
    grouping = canonicalise.grouping
    try:
        with os.scandir(extended_path(folder)) as scan:
            entries = sorted(scan, key=lambda entry: entry.name)
    except OSError as error:
        return ["cannot be listed: %s" % error]

    files, folders_inside = [], []
    for entry in entries:
        if canonicalise.is_reparse_point(entry):
            continue
        try:
            is_directory = entry.is_dir(follow_symlinks=False)
        except OSError:
            continue
        (folders_inside if is_directory else files).append(entry.name)

    reasons = []
    if files:
        images, videos = grouping.count_media(
            files, *grouping.extension_sets(config), grouping.preview_extensions(config)
        )
        if images or videos:
            reasons.append(
                "holds %d image(s) and %d video(s) of its own -- C3; "
                "moving them down is C4, for the fixing tool" % (images, videos)
            )
        other = len(files) - images - videos
        if other:
            reasons.append("holds %d loose file(s) that are not media (C3)" % other)

    # Read from the taxonomy, never spelled here (S4).
    geolocations = taxonomy.taxonomy_folder(config, "geolocations")

    parking_areas = {}
    tracks = 0
    for name in folders_inside:
        if stamps.day_prefix(name) or name in promoted:
            continue  # promoted: an undated group this pass is stamping (C1a)
        if parking.is_parking_area(name):
            # H2: a group is a level dated folders sit on, so it is a level a
            # parking area may sit on -- it holds the children this group has
            # emptied, and the companions whose subjects have gone (H9). C3
            # allows one of each kind, counted by name for that reason.
            parking_areas[name] = parking_areas.get(name, 0) + 1
            if parking_areas[name] > 1:
                reasons.append("holds more than one %r (C3, H2)" % name)
            continue
        if name.casefold() == geolocations.casefold():
            # C3a: the one taxonomy subfolder a group may hold -- a track
            # covering the whole trip, which no single dated child can claim.
            # One only, and its contents are excluded from the span and the
            # counts (C14), which is why nothing here looks inside it.
            tracks += 1
            if tracks > 1:
                reasons.append("holds more than one %r (C3a)" % name)
            continue
        reasons.append(
            "holds %r, which is not a dated folder, %s or %s (C3, C3a)"
            % (name, " or ".join(parking.PARKING_AREAS), geolocations)
        )
    return reasons


def step_group_markers(run):
    """Mark, time and span every group; report what section 3 leaves open."""
    grouping = canonicalise.grouping
    config = canonicalise._config()
    refused = []

    # C1a: undated folders holding dated children are groups nobody stamped.
    # Found first, so the folder above one counts it among its dated children
    # in this same pass rather than on the next run.
    undated = undated_groups(run, config, refused)
    promoted = {}  # path -> the name it will carry, for the parent's count
    stamped = []

    folders = dated_folders(run) + list(undated)
    # Deepest first, so renaming a child never invalidates a parent's recorded
    # path -- the same reason every walk here is bottom-up.
    folders.sort(key=lambda path: (len(path.parts), str(path).lower()), reverse=True)

    renames, groups, unmarked = [], 0, 0
    # Where each group's description came from, so the step can say whether it
    # carried a name across, read one off the children, or is asking for one.
    agreed, awaiting = [], []
    for folder in folders:
        promoted_here = {path.name for path in promoted if path.parent == folder}
        if folder in undated:
            groups += 1
            for reason in group_violations(folder, config, promoted_here):
                run.non_compliant.append((folder, reason))
            target, reason = undated_group_target_name(
                folder, undated[folder] + [folder / name for name in promoted_here],
                refused)
            if target is None:
                run.non_compliant.append((folder, "undated folder holding dated "
                                          "children, not stamped: %s" % reason))
                continue
            promoted[folder] = target
            stamped.append(folder)
            renames.append((folder, folder.with_name(target)))
            continue
        children = dated_children(folder, refused)
        if children is None:
            continue
        # A promoted sibling is a dated child already, under the name it is
        # about to carry -- counted, and offered to the description vote.
        children = sorted(
            children + [path.with_name(name) for path, name in promoted.items()
                        if path.parent == folder],
            key=lambda path: path.name)
        carries = grouping.carries_group_marker(folder.name)
        if not children and not carries:
            continue  # an ordinary leaf: nothing to say
        if children:
            groups += 1
            for reason in group_violations(folder, config, promoted_here):
                run.non_compliant.append((folder, reason))
        else:
            unmarked += 1

        target, reason, source = group_target_name(
            folder, children, run, config, refused
        )
        if target is None:
            run.non_compliant.append((folder, reason))
            continue
        if children and source == "agreed":
            agreed.append((folder, grouping.group_description(target)))
        elif children and source == "unnamed":
            awaiting.append(folder)
        if target != folder.name:
            renames.append((folder, folder.with_name(target)))

    report_refused(run, refused)

    run.report(
        "ok",
        "\n%d group(s); %d folder(s) carrying the marker with no "
        "dated children left; %d undated folder(s) stamped as groups (C1a); "
        "%d name(s) to correct."
        % (groups, unmarked, len(stamped), len(renames)),
    )
    for source, target in renames:
        run.report("dim", move_pair(source, target.name))

    if agreed:
        run.report(
            "ok", "\n%d group(s) named from what their children agree on:" % len(agreed)
        )
        for folder, description in agreed:
            run.report("dim", move_pair(folder.name, description))
    if awaiting:
        # Not a violation and not in ``non_compliant``: a group with no name is
        # a conforming group. This is the one thing in the step addressed to a
        # person rather than to the archive, so it is stated plainly and left.
        run.report(
            "warn",
            "\n%d group(s) nobody has named, marked %s -- their "
            "children disagree or are themselves unnamed, and a "
            "name for them is not this tool's to invent:"
            % (len(awaiting), grouping.TO_LABEL_MARKER),
        )
        for folder in awaiting:
            run.report("dim", "  %s" % folder)
            run.flag(AWAITING_A_NAME, folder, "marked %s" % grouping.TO_LABEL_MARKER)

    failures = 0
    if run.apply:
        # Deepest first, as they were gathered: a child is renamed before the
        # parent whose path was recorded when the child still had its old name.
        attempts, delay_seconds = canonicalise.configured_retry()
        for source, target in renames:
            try:
                if path_key(source) != path_key(target) and os.path.lexists(extended_path(target)):
                    raise FileExistsError("N4 target already exists: %s" % target)
                run.journal.write("group_rename_intent", source=str(source), target=str(target))
                if run.journal.path is None:
                    raise OSError("T3 group rename requires a writable journal")
                canonicalise.rename_path(source, target, attempts, delay_seconds)
                run.journal.write("group_rename", **{"from": str(source), "to": str(target)})
            except OSError as error:
                run.report(FAILED, "FAILED %s: %s" % (source, error))
                run.flag(RENAME_FAILURES, source, str(error))
                failures += 1

    run.journal.write(
        "group_markers",
        groups=groups,
        unmarked=unmarked,
        renamed=len(renames),
        named_from_children=len(agreed),
        awaiting_a_name=len(awaiting),
        failures=failures,
        applied=bool(run.apply),
    )

    if failures:
        return 2
    if not run.apply and renames:
        run.report(
            "ok",
            "\n%d folder(s) to rename. Nothing was changed. "
            "Re-run with --apply." % len(renames),
        )
        return 1
    return 0
