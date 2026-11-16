r"""Bring an existing archive onto the current conventions, in one pass.

This is the front door for restructuring work: the steps that turn a tree
written by an older Photosorter, an older grouper or a third-party tool into
the shape ``ARCHIVE_STANDARD.md`` describes, run in the one order that makes
sense, over one target, with one set of safety rules.

    0. Re-time shots against timezone.json   retime_plan.py (camera clocks,
                                   trips, calibrations; asks per folder:
                                   yes / yes to all / no; --from/--to bound it)
    1. Canonicalise names and park the empty
                                   tools/canonicalise_timestamp_names.py
    2. Reunite companions and sidecars     companion_matching.py
    3. Group the "__TO_SPLIT__" folders, one at a time, in the grouper GUI
    4. Reunite companions and sidecars     companion_matching.py
    5. Canonicalise names and park again
                                   tools/canonicalise_timestamp_names.py
    6. Mark and time the groups    ARCHIVE_STANDARD.md section 3
    7. Check compliance with the archive standard
    8. Fix compliance with the archive standard (prompted C4/C12 migrations)

What steps 1 and 5 settle about a folder
----------------------------------------
Its **time**, and whether it still belongs in the month at all. Both come off
the same reading of what the folder holds, so they happen together.

N3 makes a folder's time an equality -- it *is* the capture time of the
folder's earliest file -- rather than a default, so a prefix that disagrees is
corrected and not merely filled in when blank. A day stamped before an earlier
pass moved its early shots into a sibling goes on naming a photograph that is
no longer in it. A group is not retimed here (C11 maintains both ends of its
span together), and neither is a folder whose earliest file is not a capture
that day may hold (N7) -- that one is reported MISTIMED, because one stray from
another year must not rewrite the name of a day that was right.

A folder that turns out to hold **no file anywhere** is parked in the
"__EMPTY_SUBFOLDERS" on its own level, which is where H4 says it belongs:
"parked rather than offered to a grouper", rather than left in the month for
every later run to notice again and pass over again. Empty means no files;
subfolders below it are not files, do not keep it out, and travel with it. What
the folder is called decides nothing -- marked, placeholdered or named by a
person, H3 parks it under its own name, so nothing a name recorded is lost.

The name is never the evidence for either. It records what some earlier run
found, so the folder is read off the disk before anything moves, over the same
walk that refuses a reparse point everywhere else (T4); a folder that cannot be
read in full is not called empty. Reading the disk is also what makes the park
visible in a dry run, before any "(EMPTY)" has been written: "--apply" is still
what moves anything.

Only the folders worth opening
------------------------------
Step 3 opens a marked folder only when it has an image or a video **at its top
level**, which is the whole of what the grouper's thumbnail grid shows. A
folder can carry the marker and still have nothing for it to do: an earlier
pass already split the day into sub-events, or the day's files all sit in
"__RAW" or a legacy "__VIDEOS". Opening one of those puts an empty grid in
front of the reviewer and waits for them to close it, and on a batch of ninety
that is the difference between a job and an afternoon. They are listed, with
the reason, rather than dropped silently; "--open-all" opens them anyway.

A folder holding nothing at all reaches step 3 only when step 1 was skipped or
could not park it -- a run of "--steps 3" alone, a folder with no level above
it allowed to hold a parking area (H2). It is passed over on the same grounds.

Counted in, counted out
-----------------------
The grouper is another project, and it is bound by neither T1 ("no file is
deleted") nor T2 ("rename, never replace"). Handed two files captured in the
same second it has renamed both onto one name and lost the one underneath,
silently, with nothing in any log to say the second had ever existed.

So step 3 brackets every window with a count and journals both readings (T9).
Four totals, and a window may lower none of them -- files, media, sidecars and
bytes -- because none of them subsumes another. A sidecar lost while the
grouper writes a state file of its own leaves the file count exactly where it
was; a file overwritten in place leaves all three counts where they were and
moves only the byte total. A sidecar is not a lesser file either: it is the
only record of what the camera said about a shot, and X3 makes a stranded
companion the only surviving evidence that its subject existed.

Any of the four coming back lower ends the run on the spot: the alarm names
what went, the batch opens nothing else, and steps 4 to 8 never start --
because each of them rewrites names, and the names are the last record of what
the missing file was called and where it sat.

The count is over the folder's **parent**, not the folder. Splitting a day is
allowed to consume the folder the window was opened on, so a count scoped to
the folder would read zero after every successful split. Everything a window
is supposed to do happens inside that parent and leaves its total alone. The
closing count is kept and reused as the next window's opening count when the
two share a parent, which also brackets the gap between them.

The count is taken off the disk, never off the folder's own name: the
canonicaliser counts the whole subtree when a top level is bare, so a day
whose every file sits in a subfolder is still named "__TO_SPLIT__(v=3)"
while having nothing to show.

Why everything happens twice
---------------------------
Step 1 is what makes step 3 possible: the grouper is opened on folders
carrying the "__TO_SPLIT__" marker, and a legacy "- 1. ######" day does not
carry it until the canonicaliser has rewritten the tail. Step 1 also gives
every folder the time of its earliest file, so two days that would otherwise
collide on a bare date are separated before anything else runs.

Step 2 is reconciliation over an archive nobody has touched yet: the point of
this tool is already-archived material, where earlier passes and third-party
tools have left companions stranded and sidecars a level too high. Healing
that **before** the GUI opens is what puts a whole shot in front of the
reviewer instead of half of one.

Step 4 is the same engine over what step 3 has just done, and is the reason
the pipeline has the stage at all: splitting a day moves only the top-level
representatives, leaving every RAW, sidecar and preview behind in the event
folder's taxonomy subdirs. Without this pass they stay behind for good.

Step 5 is what makes steps 3 and 4 durable: the grouper writes its own names,
on its own convention, and rebuilds a count bracket from scratch every time it
touches a folder -- dropping the "e"/"s" audit markers, and leaving the
sub-event folders it creates stamped in whatever shape it favours. Step 4 then
moves files between folders, which changes those counts again. Running the
canonicaliser last folds all of it back onto the canonical form and re-derives
the audit markers from what is finally on disk.

What step 6 does
----------------
Section 3 of the standard: a dated folder holding dated child folders is a
*group*, it says so after its start stamp -- "___GROUP___[ Polska ]" -- and the
name states both ends of the span it covers, the start stamp opening it and
" ___end" closing it, each read off the subtree. A folder that stopped holding
dated children loses the marker and the span again. It runs after step 5 because the grouper (step 3) creates and
destroys exactly those parent/child relationships, and after the second
canonicalise pass because that is what settles the child names the span is
computed from.

It rewrites only the marker and the two stamps. The date a group starts on is
never derived from its contents (N6), media is never moved out of a group (C4)
and no group is moved between month folders (C12) by step 6. These settled
migrations belong to step 8, which displays and confirms them before writing.

What reconciliation does
------------------------
Seven passes, in this order and no other:

  * ``hoist_parking_areas`` -- every nested parking area is merged into the
    one of its own name directly below its month folder: an
    ``__EMPTY_SUBFOLDERS`` into that month's ``__EMPTY_SUBFOLDERS``, an
    ``__ORPHANS`` into its ``__ORPHANS`` (H4/H9). It runs first so parked
    days cannot re-enter any of the active-archive passes.
  * ``migrate_legacy_videos`` -- every video in a case-variant ``__VIDEOS``
    moves up beside the images when its filename or intrinsic metadata dates
    it. A genuinely undatable video is tagged and routed to
    ``__VIDEOS_TO_RENAME``; a metadata-reader failure leaves it untouched.
    Sidecars/previews travel with the subject, and the recursively verified
    empty legacy folder is parked below the month (V12/L4).
  * ``migrate_legacy_containers`` -- "##   EXIFs   ##" becomes "__EXIF" and
    "##   RAWs   ##" becomes "__RAW". Renamed outright where nothing of that
    name is there yet; where one is, each file moves across and a collision is
    settled by checksum. An emptied container is parked in the
    "__EMPTY_SUBFOLDERS" beside the dated folder it sat in -- one level up,
    since a leaf day is not a level a parking area may sit on (H2) --
    numbered when that name is taken. A
    container with no modern equivalent -- "old_EXIF", the three "FILES"
    holders -- is reported and never touched.
  * ``reconcile_folder`` -- a companion left in an event folder's taxonomy
    subdir follows the representative the grouper moved into a sibling
    sub-event. Matched on capture time, because the representative has been
    renamed since.
  * ``place_companions`` -- X10 and X13: a companion goes into the folder
    directly inside the one that holds its subject -- an "._exif" sidecar into
    "__EXIF", a ".thm" or ".lrv" preview into "__PREVIEWS". Canonical X1
    names match directly; historical EXIF names without the media extension
    match by stem and X10 location, then are renamed onto X1 (X1a).
  * ``generate_missing_raw_sidecars`` -- after tolerant matching has removed
    the false positives, every genuinely uncovered RAW is passed to ExifTool.
    Its canonical X1 sidecar is placed in the RAW folder's ``__EXIF`` (X14).
  * ``extract_missing_embedded_videos`` -- every motion photo whose video has
    not been lifted out yet is found (sniffed, then confirmed by ExifTool
    reading the file) and, under ``--apply``, extracted to
    ``__VIDEOS_EXTRACTED\<still's full name>.MOTION.mp4`` beside it (X16). A
    dry run lists each one. The still is never rewritten.

The order is the dependency order. Parking and legacy names are normalized
first. Reconciliation moves subjects; placement then settles every sidecar it
can read, including historical names. Only then is a RAW called genuinely
missing and given a newly extracted sidecar, and a motion photo called
unextracted -- an extraction placement has just brought home is not missing.

**A sidecar is looked for anywhere in the target**, at any depth and across
year trees -- placement indexes every tree of the run at once before it moves
anything. That is what lets one stranded in a different event folder, or a
different year, find its subject.

**Only a dated folder holds subjects.** A media file outside one is not a
candidate however plausible its name: the archive's shape is what says which
files are the archive's, and a stray JPG in a working folder must not become
the answer to some sidecar's search. The date format is read loosely, as N1
allows -- a leading "YYYY-MM-DD" is enough, with or without the weekday and
the time. A day folder that never gained a time is still a day folder.

For sidecars, placement is the migration section 6 asks for. Older ``._exif``
files may omit the media extension or differ in extension case; those are read
case-insensitively, resolved by stem plus X10 location, and renamed onto X1.
Previews use the same stem fallback. A stem still shared by multiple candidates
at the same location is not knowable and is left for review.

A companion whose subject cannot be found is **left exactly where it is** and
reported. It is the only surviving record that the subject existed (X3), and
moving it on a guess would lose the one thing it still says.

The parking migration is ``parking.py``; matching is
``companion_matching.py``; legacy-video migration is ``legacy_videos.py``;
ExifTool invocation is the shared leaf ``exiftool_sidecars.py``. This tool
supplies only the archive-level ordering, dry-run/journal behavior and safe
moves.

Folders that fit no shape
-------------------------
Anything the walk meets that is neither a dated folder, nor an allowed
subfolder, nor a holding area, nor a recognised legacy container is collected
and printed **at the end of the run, in red**. A structural problem noticed
halfway through a rename report scrolls past; these are the one part of the
output somebody has to act on by hand. Reported, never fixed -- what to do with
a folder the standard does not describe is a decision, and steps 7 and 8 are
where that will live once the standard leaves draft.

What the output is shaped around
--------------------------------
A run prints thousands of lines, and two questions decide what happens next:
did this step leave anything for a person, and did the run as a whole succeed.
Neither survives being read out of a wall of renames, so neither is left in
one.

**Every step closes with a framed verdict** -- green when it left nothing, red
when it did, naming what it flagged. **The run closes with two frames and
nothing after them**: every issue it gathered, in full, grouped by kind; and
then the summary, with the verdict in a heavy box of its own. The summary is
last deliberately: whichever block is printed last is the one still on the
screen when the run ends.

An issue is anything the tool deliberately declined to settle -- a folder that
fits no shape, a reparse point it would not follow, a companion with no
subject, a group nobody has named, a step that did not finish. None of them is
fixed for you, and each is listed with the reason it was left.

**Every line this tool says itself is tagged " [restructure] " and cyan**, and
every line it relays from a tool it called -- the canonicaliser's rename
report, the grouper's stderr, the matching engine's log, ExifTool's -- is
neither. Run together they are a wall; told apart, "which of these was the
restructurer complaining about?" stops being a question. The tag is always the
same colour whoever is speaking about whatever: the colour says who, and the
message keeps whatever colour its own meaning earned, so an ``ok`` stays
green, a ``warn`` yellow and a failure red inside a cyan-tagged line.

The frames are box-drawing characters where the console can encode them and
ASCII where it cannot: this prints to whatever code page the machine happens
to have, and a ``UnicodeEncodeError`` raised while drawing the summary would
lose the very lines the frame exists to make unmissable. Colour goes to a
terminal only, and ``--no-colour`` turns it off; the frames stay either way,
because a redirected log needs the shape as much as a console does.

The verdict answers "is there anything left for me?"; the **exit code** answers
"did the tool do its work?" -- and they are not the same question. A run that
finds twenty folders the standard cannot describe did its work perfectly and
exits 0, with a red banner saying twenty things are waiting.

A dry run does each thing once
------------------------------
Steps 4 and 5 repeat 2 and 1 to clean up after the grouper. In a dry run the
grouper never opens, so nothing has changed between the passes and the second
would print the first's report word for word. Those are skipped, with a line
saying why. Asked for on their own (``--steps 5``) they still run: nothing came
before them to repeat.

Steps 7 and 8: inspect, then repair
-----------------------------------
Step 7 checks active year/month/event structure, group and leaf names, taxonomy
nesting, group geodata, file placement and unresolved videos, reporting rule
IDs. Step 8 offers C4/C12 migrations and V11 capture-time decisions, then
refreshes names and checks the result. Unknown structure and ambiguous
attributions remain pending. Reports and dry runs never prompt or write.

``--video-times decisions.json`` supplies human capture-time decisions keyed by
video path relative to the explicit run target, with ISO local timestamps as
values. Without it an applied interactive run asks for each unresolved video;
blank input leaves it waiting. ``--yes`` never invents an answer.

TARGETS
-------
The default target is the canonicaliser's: the year folder under the
configured archive root (``paths.root_folder`` in config.json), chosen with
``--year``. Beyond that, anything can be named explicitly::

    (no target)                       <root_folder>\<year>
    --year ALL                        <root_folder>, every year it holds
    "d:\__PHOTOS_BACKUP" --year 2024  a year tree on another local disk
    "d:\__PHOTOS_BACKUP" --year ALL   every year tree of that archive
    "d:\__PHOTOS_BACKUP"              a whole archive root: every year tree
    "\\NAS\PhotoBackup" --year 2024   the same, on a network device
    "z:\Photos\2024\07. July\..."     any folder inside an archive

Naming an **archive root** -- a folder holding year folders -- restricts the
run to those year trees, because rule P1 of the standard, and its section 0,
put everything else at a root ("____INGEST_PIPELINE", "____TO_SORT") out of
scope. A tool that walked into the ingest pipeline would be renaming files
still in flight.

``--year ALL`` (PS-6) reads the root for the years it actually holds and runs
each of them as a run of its own -- its own journal, its own summary -- oldest
first, closing with one frame covering the lot. That is not the same as naming
the root, which is a single run over every year tree at once: a year is what
every step is scoped to and what the canonicaliser journals against, so a year
per run is what leaves a per-year record to undo. A network root is confirmed
once, up front, rather than once per year, and a year that stops does not stop
the years after it. Nothing needs listing or keeping up to date: a gap year
costs nothing and a year added since the last run is picked up unnamed.

SAFETY
------
The archive is the only copy of some of these photographs, and a network
target multiplies every way a run can go wrong. This tool therefore:

  * **reports; it changes nothing** without ``--apply``. A dry run lists the
    renames the canonicaliser would make and the folders the GUI would be
    opened on, and touches neither;
  * **refuses a target that does not look like an archive** -- one that is
    neither a year folder, nor inside one, nor holds any -- so a mistyped path
    or a bare drive letter stops here rather than at the first rename
    (``--force-target`` overrides, deliberately awkwardly);
  * **resolves a mapped drive letter to its UNC once, up front**, and hands
    every step the resolved path, so a letter remapped mid-run cannot
    re-point the rest of it at a different server (``--keep-drive-letter``
    opts out);
  * **never follows a reparse point** -- junction, symlink, mount point --
    when scanning for folders to group, and reports each one it refused, so a
    junction planted on a share cannot walk the run out of the target tree;
  * **re-checks every folder immediately before opening the GUI on it**: still
    inside the resolved root, still not a reparse point, still a directory. A
    folder can be renamed or split away by the previous window in the batch;
  * **moves a companion with ``os.rename``**, never ``os.replace`` and never a
    copy-and-delete, so an unexpected collision fails loudly instead of
    destroying the file it lands on (T2), and never over an existing file: a
    companion already at its destination is left where it is and reported;
  * **will not run an interpreter off the network.** The grouper is launched
    from the paths in config.json, and if either sits on a share or a mapped
    drive the run stops: an executable on a share is an executable somebody
    else can replace between one folder and the next
    (``--allow-network-tool`` overrides);
  * **passes folder names as an argument vector**, never through a shell, so
    an event somebody labelled with an ampersand reaches the GUI as a name;
  * **asks before it writes** to a network target, and refuses to apply at all
    with no terminal to ask at unless ``--yes`` says the run is unattended;
  * **handles no credentials of any kind.** Authenticating a share is the
    operating system's job, and this tool will not accept a password.

Every applied run appends to a journal recording what each step did and which
folders were opened. The canonicaliser writes its own rename journal per year
tree, and ``--undo`` on that tool replays those renames backwards; step 3 is
not undoable, because what the GUI does inside a folder is the user's own
work.

Nothing here redefines a convention. The steps, the path-safety primitives and
the config reader are loaded from ``tools/canonicalise_timestamp_names.py``,
the "__TO_SPLIT__" marker from ``src/pipeline_stages/grouping_names.py``, the
grouper's location and command line from
``src/pipeline_stages/grouper_launch.py``, and the whole of reconciliation
from ``src/pipeline_stages/companion_matching.py`` -- without going through
``import src.pipeline_stages...``, because that package's ``__init__`` imports
every pipeline stage (exiftool, dashboard, converters) and a maintenance tool
must run on a bare interpreter with none of that installed. See
``load_leaf_package`` for how the last of those is reached.

Usage:
    python tools/restructure_archive.py [TARGET] [--year YYYY|ALL] [--apply]
    python tools/restructure_archive.py [TARGET] --steps 2,4 --apply
    python tools/restructure_archive.py [TARGET] --list-to-split

Exit codes: 0 = nothing left to do, 1 = changes pending or failures, 2 = error.
"""

import datetime  # noqa: F401 -- re-exported, as every name below is
import sys
from pathlib import Path

# The tool's parts live in the ``restructure`` package beside this file. A
# script run puts this folder on ``sys.path`` already; a load by file path
# (the tests, the dashboard) does not, so it is added here either way.
_TOOLS_DIR = str(Path(__file__).resolve().parent)
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)

from restructure import (
    base, canonicalise_step, compliance_step, console, empty_folders, group_markers,
    grouping_step, issues, journal, reconcile_step, retime_step, runner, targets,
)  # noqa: E402,F401

from restructure.base import (
    ALL_YEARS, CANONICALISE_TOOL_PATH, CONFIRM_WORD, FAILED, GROUPER_LAUNCH_MODULE_PATH, OK,
    PENDING, PIPELINE_STAGES_DIR, REPO_ROOT, SKIPPED, STANDARD_PATH, TO_SPLIT_MARKER,
    YEAR_FOLDER_RE, canonicalise, colourise, dimensions, embedded_videos, exif_sidecars,
    extended_path, grouper, inside, legacy_videos, load_leaf_package, load_module, matching,
    parking, path_key, siblings, taxonomy,
)  # noqa: E402,F401
from restructure.console import (
    COLOUR_OFF, FRAME_HEAVY, FRAME_HEAVY_ASCII, FRAME_LIGHT, FRAME_LIGHT_ASCII, FRAME_MARGIN,
    FRAME_MAX_WIDTH, FRAME_MIN_WIDTH, GLYPHS, GLYPHS_ASCII, GLYPH_WIDTH, MEANS_SOMETHING,
    MOVE_FROM_PREFIX, MOVE_TO_PREFIX, SPEAKER_COLOUR, SPEAKER_EMPHASIS, SPEAKER_GUTTER,
    SPEAKER_TAG, STEP_VERDICT_ITEMS, banner, console_can_print, frame, frame_chars, frame_width,
    glyph, line, move_pair, move_pairs, speak, target_shade,
)  # noqa: E402,F401
from restructure.issues import (
    AWAITING_A_NAME, FILES_LOST, GROUPER_FAILURES, ISSUE_NOTES, ISSUE_ORDER, NON_COMPLIANT,
    PARK_FAILURES, PASSED_OVER, RECONCILE_ERRORS, REFUSED_PATHS, RENAME_FAILURES, STEPS_FAILED,
    WANTS_A_LOOK, group_issues, issue_body,
)  # noqa: E402,F401
from restructure.targets import (
    looks_like_an_archive, path_is_reparse_point, report_refused, resolve_run_target,
    scan_roots, year_children, years_to_run,
)  # noqa: E402,F401
from restructure.journal import (
    Journal,
)  # noqa: E402,F401
from restructure.grouping_step import (
    VANISHED_TO_NAME, WindowCensus, census_classifier, find_to_split_folders, grouper_paths,
    partition_groupable, report_census, report_lost_files, report_passed_over, step_group,
    still_safe_to_open, top_level_media,
)  # noqa: E402,F401
from restructure.reconcile_step import (
    archive_checksum, archive_empty_dir_remover, archive_mover, archive_sidecar_writer,
    dated_folders, duplicates_folder, extract_missing_embedded_videos, find_parking_areas,
    generate_missing_raw_sidecars, hoist_nested_parking, step_reconcile, tree_of,
)  # noqa: E402,F401
from restructure.empty_folders import (
    folder_holds_no_files, park_empty_dated_folders,
)  # noqa: E402,F401
from restructure.canonicalise_step import (
    step_canonicalise,
)  # noqa: E402,F401
from restructure.group_markers import (
    GroupStart, Subtree, date_of, dated_children, description_for_group, description_to_keep,
    group_start, group_target_name, group_violations, is_special_folder, placeholder_tail,
    read_subtree, span_end_moment, step_group_markers, undated_group_target_name,
    undated_groups,
)  # noqa: E402,F401
from restructure.compliance_step import (
    _standard_step, _tool_api, compliance, step_standard_check, step_standard_fix,
)  # noqa: E402,F401
from restructure.retime_step import (
    RETIME_ANSWERS, TIMEZONE_PATH, ask_retime, load_time_model, step_retime,
)  # noqa: E402,F401
from restructure.runner import (
    Run, STEPS, build_parser, confirm, main, report_run_issues, report_step_verdict,
    report_summary, report_years_summary, run_one_target, selected_steps, step_header,
    year_argument,
)  # noqa: E402,F401


if __name__ == "__main__":
    sys.exit(main())
