"""Steps 2 and 4 -- migrate legacy containers, reunite companions with their
subjects, and place every one of them (sections 4.2 and 6 of the standard).
"""

import os
from pathlib import Path

from .base import (
    FAILED, REPO_ROOT, canonicalise, embedded_videos, exif_sidecars, extended_path, inside,
    legacy_videos, matching, parking, path_key, taxonomy,
)
from .console import (
    move_pair,
)
from .issues import (
    RECONCILE_ERRORS, WANTS_A_LOOK,
)
from .targets import (
    report_refused,
)

# --------------------------------------------------------------------------
# Steps 2 and 4 -- reunite companions with their subjects
# --------------------------------------------------------------------------


def dated_folders(run):
    """Every dated folder under the target, parents before children.

    A dated name is what marks an event folder (N1); a month folder
    ("07. July") and a taxonomy subfolder are not dated and are skipped. The
    walk is the canonicaliser's, so a reparse point is refused here exactly as
    it is everywhere else (T4).
    """
    found, refused = [], []
    for tree in run.trees:
        root_key = path_key(tree)
        for directory, _files in canonicalise.walk_bottom_up(tree, root_key, refused):
            if path_key(directory) == root_key:
                continue
            if canonicalise.stamps.day_prefix(
                directory.name
            ) and not parking.is_inside_parking_area(directory):
                found.append(directory)
    report_refused(run, refused)
    # Sorting the paths puts a parent before its children, which is the order
    # the two passes want: companions are distributed out of the event folder
    # the grouper was opened on, and sidecars are placed from the top down.
    found.sort(key=lambda path: str(path).lower())
    return found


def archive_mover(run):
    """The move the engine performs, or a recorder when this is a dry run.

    Applying goes through the canonicaliser's ``rename_path``: ``os.rename``,
    never ``os.replace``, so an unexpected collision fails loudly instead of
    destroying the file it lands on (T2), retried so a dropped SMB handle does
    not strand a folder half-reconciled.
    """
    if not run.apply:

        def record(source, target):
            run.planned.append((Path(source), Path(target)))
            return Path(target)

        return record

    attempts, delay_seconds = canonicalise.configured_retry()

    def move(source, target):
        target = Path(target)
        os.makedirs(extended_path(target.parent), exist_ok=True)
        return canonicalise.rename_path(source, target, attempts, delay_seconds)

    return move


def archive_checksum(run):
    """The MD5 the placement pass compares two same-named companions with.

    Chunked, at the size ``safety.hash_chunk_size`` configures, because a
    sidecar is small but a ".lrv" proxy is not and this runs over a share.
    """
    chunk_size = (
        canonicalise._config().get("safety", {}).get("hash_chunk_size", 1024 * 1024)
    )

    def checksum(path):
        return matching.default_checksum(Path(path), chunk_size)

    return checksum


def archive_sidecar_writer(run):
    """Write ExifTool text once, exclusively, or record the dry-run action."""
    if not run.apply:

        def record(target, _text, source):
            run.planned_video_sidecars.append((Path(source), Path(target)))

        return record

    def write(target, text, source):
        target = Path(target)
        os.makedirs(extended_path(target.parent), exist_ok=True)
        # Exclusive creation is the sidecar-writing equivalent of T2's
        # os.rename rule: an unexpected destination is never replaced.
        with open(extended_path(target), "x", encoding="iso-8859-1") as output:
            output.write(text)
        run.journal.write(
            "video_sidecar_generated", video=str(source), sidecar=str(target)
        )

    return write


def generate_missing_raw_sidecars(run, placement, config, move):
    """Generate canonical X1/X10 sidecars for RAW media still uncovered (X14)."""
    if exif_sidecars.SIDECAR_SUFFIX not in matching.sidecar_extensions(config):
        return 0, 0
    raw_exts = {
        extension.lower()
        for extension in config.get("extensions", {}).get("raw_images", [])
    }
    raw_missing = [
        path for path in placement.missing_sidecars if path.suffix.lower() in raw_exts
    ]
    other_missing = [
        path
        for path in placement.missing_sidecars
        if path.suffix.lower() not in raw_exts
    ]
    settings = config.get("raw_sidecar_generation", {})
    if not raw_missing or settings.get("enabled", True) is False:
        return 0, 0

    run.report(
        "bold", "\nRAW sidecars: %d missing after tolerant matching" % len(raw_missing)
    )
    for raw in raw_missing:
        run.report("dim", "  %s" % raw)

    if not run.apply:
        run.planned_generations.extend(raw_missing)
        placement.missing_sidecars = other_missing
        placement.media_without_sidecar = len(other_missing)
        run.report(
            "ok",
            "  %d RAW sidecar(s) to generate with ExifTool "
            "under --apply." % len(raw_missing),
        )
        return len(raw_missing), 0

    def log(message):  # ExifTool's own words
        run.report("warn", "  %s" % message, speaker=False)

    generated = exif_sidecars.generate_adjacent_sidecars(
        raw_missing,
        exif_sidecars.exiftool_command(config, REPO_ROOT),
        log=log,
    )
    completed = set()
    move_errors = 0
    for temporary in generated.created:
        raw = Path(str(temporary)[: -len(exif_sidecars.SIDECAR_SUFFIX)])
        destination = (
            Path(taxonomy.sidecar_subdir(raw.parent, config, "exif")) / temporary.name
        )
        try:
            move(temporary, destination)
        except Exception as error:
            run.flag(
                RECONCILE_ERRORS,
                destination,
                "generated sidecar could not be placed: %s" % error,
            )
            run.report(
                FAILED,
                "  ! could not place generated sidecar %s: %s" % (temporary, error),
            )
            move_errors += 1
            continue
        completed.add(os.path.normcase(os.path.abspath(str(raw))))
        run.journal.write(
            "raw_sidecar_generated", raw=str(raw), sidecar=str(destination)
        )
        run.report("dim", "  + %s" % destination)

    failed_raws = [
        raw
        for raw in raw_missing
        if os.path.normcase(os.path.abspath(str(raw))) not in completed
    ]
    placement.missing_sidecars = other_missing + failed_raws
    placement.media_without_sidecar = len(placement.missing_sidecars)
    errors = generated.errors + move_errors
    run.report(
        "bold",
        "Generated and placed %d/%d RAW sidecar(s)%s."
        % (
            len(completed),
            len(raw_missing),
            " with %d error(s)" % errors if errors else "",
        ),
    )
    return len(completed), errors


def extract_missing_embedded_videos(run, config):
    """Extract the video every motion photo still keeps to itself (X16).

    Runs last, once placement has settled every companion: an extraction
    stranded in the wrong folder has been moved to its still by then, so only
    a still with none anywhere is called missing. Where a dry run has only
    *planned* those moves, a still with an extraction anywhere in the tree is
    passed over for the same reason.

    Returns ``(extracted or to extract, failures)``. A dry run reads -- it
    sniffs files and asks ExifTool -- and writes nothing.
    """
    if not embedded_videos.extraction_enabled(config):
        return 0, 0
    # Silent: placement has just walked the same trees and reported whatever
    # this walk would meet on the way.
    survey = matching.survey_trees(run.trees, config)
    extracted_anywhere = {
        subject.casefold()
        for _path, _folder, key, subject, _extension in survey.companions
        if key == embedded_videos.EXTRACTED_VIDEOS_KEY
    }
    stills = [
        Path(folder) / name
        for name, folder in survey.media
        if name.casefold() not in extracted_anywhere
    ]
    exiftool = exif_sidecars.exiftool_command(config, REPO_ROOT)
    pending = embedded_videos.find_pending(stills, config, exiftool)
    run.report(
        "dim",
        "Motion photos: %d still(s) without an extraction checked, %d read by "
        "ExifTool, %d already extracted"
        % (pending.examined, pending.probed, pending.already_extracted),
    )
    if not pending.pending:
        return 0, 0

    run.report(
        "bold",
        "\nMotion photos: %d carry a video not yet extracted" % len(pending.pending),
    )
    if not run.apply:
        for subject in pending.pending:
            run.report("dim", "  %s" % subject)
            run.report(
                "dim", "    -> %s" % embedded_videos.extracted_video_path(subject, config)
            )
        run.planned_extractions.extend(pending.pending)
        run.report(
            "ok",
            "  %d video(s) to extract with ExifTool under --apply."
            % len(pending.pending),
        )
        return len(pending.pending), 0

    def exiftool_log(message):  # ExifTool's own words
        run.report("warn", "  %s" % message, speaker=False)

    result = embedded_videos.extract(pending.pending, config, exiftool, exiftool_log)
    for subject, target in result.created:
        run.journal.write("embedded_video_extracted", still=str(subject), video=str(target))
        run.report("dim", "  + %s" % target)
    failures = 0
    for subject in result.missing:
        failures += 1
        run.flag(RECONCILE_ERRORS, subject, "embedded video could not be extracted (X16)")
        run.report(FAILED, "  ! no video extracted from %s" % subject)
    for subject, target in result.not_video:
        failures += 1
        run.journal.write("embedded_video_extracted", still=str(subject), video=str(target))
        run.flag(RECONCILE_ERRORS, target, "extraction does not open as a video (X16)")
        run.report(FAILED, "  ! %s does not open as a video" % target)
    failures += result.errors
    run.report(
        "bold",
        "Extracted %d/%d embedded video(s)%s."
        % (
            len(result.created),
            len(pending.pending),
            " with %d error(s)" % failures if failures else "",
        ),
    )
    return len(result.created), failures


def find_parking_areas(run):
    """Every parking area in the target (H4), safely and deepest first."""
    found, refused = [], []
    for tree in run.trees:
        root_key = path_key(tree)
        for directory, _files in canonicalise.walk_bottom_up(tree, root_key, refused):
            if parking.is_parking_area(directory.name):
                found.append(directory)
    report_refused(run, refused)
    found.sort(key=lambda path: (len(path.parts), str(path).lower()), reverse=True)
    return found


def archive_empty_dir_remover(run):
    """Remove one verified-empty parking shell, or record that dry-run action."""
    if not run.apply:

        def record(folder):
            run.planned_removals.append(Path(folder))

        return record

    attempts, delay_seconds = canonicalise.configured_retry()

    def remove(folder):
        folder = Path(folder)
        canonicalise.with_retry(
            lambda: os.rmdir(extended_path(folder)), attempts, delay_seconds
        )
        run.journal.write("parking_shell_removed", folder=str(folder))

    return remove


def hoist_nested_parking(run, move):
    """Apply H2/H6 before any reconciliation pass descends into the tree."""
    areas = find_parking_areas(run)

    def log(message):  # the parking engine's own
        run.report("dim", "  %s" % message.strip(), speaker=False)

    def journalled_move(source, target):
        result = move(source, target)
        if run.apply:
            run.journal.write(
                "parking_entry_hoisted", source=str(source), target=str(target)
            )
        return result

    report = parking.hoist_parking_areas(
        areas,
        log=log,
        move=journalled_move,
        remove_empty=archive_empty_dir_remover(run),
        dry_run=not run.apply,
    )
    if report.misplaced:
        run.report("bold", "Nested parking areas: %s" % report.summary())
    return report


def tree_of(folder, run):
    """The run tree ``folder`` sits in, or the first tree as a fallback."""
    key = path_key(folder)
    for tree in run.trees:
        if inside(path_key(tree), folder):
            return tree
    return run.trees[0]


def duplicates_folder(folder, run, config):
    r"""Where a companion that lost a name collision is parked (S7).

    **Inside the dated folder the subject sits in** -- the timestamped event
    folder, never a group and never the year. A loser parked beside the file
    whose name it lost stays with its own event: it travels when that event is
    moved, renamed or regrouped, it is reviewed with the shots it belongs to,
    and it is still there after the year tree it came from is reorganised. The
    earlier arrangement pooled a whole year's losers at ``<year>\__DUPLICATES``,
    which made them easy to count and impossible to put back -- once a file is
    two folder levels from its event, only its name says where it came from.

    A **group** never holds one (C3: a group holds no files but geodata), so
    the walk climbs past a group to the dated leaf below it and, failing that,
    keeps the year-level folder as a last resort -- which is also where an
    archive written before this rule already has one.

    The name itself is read from the taxonomy, never spelled here (S4).
    """
    folder = Path(folder)
    tree = Path(tree_of(folder, run))
    parking = taxonomy.taxonomy_folder(config, "duplicates")
    for candidate in (folder, *folder.parents):
        if not inside(path_key(tree), candidate) and path_key(candidate) != path_key(tree):
            break
        if not canonicalise.stamps.day_prefix(candidate.name):
            continue
        if canonicalise.grouping.carries_group_marker(candidate.name):
            continue          # a group parks nothing; keep climbing
        return candidate / parking
    return tree / parking


def step_reconcile(run, label):
    """Migrate the legacy containers, reunite companions, place every one of them.

    Seven passes, in this order and no other:

    1. Nested ``__EMPTY_SUBFOLDERS`` areas are hoisted and merged into the one
       directly below their month folder (H2/H6). Parked folders are excluded
       from every pass that follows.
    2. Legacy ``__VIDEOS`` is drained: datable videos move up beside images;
       undatable ones are tagged and routed for review (V1/V4/V8).
    3. ``migrate_legacy_containers`` -- ``##   EXIFs   ##`` becomes ``__EXIF``
       and ``##   RAWs   ##`` becomes ``__RAW``, so everything after this reads
       one set of folder names instead of two.
    4. ``reconcile_folder``, per dated folder -- the engine the pipeline stage
       runs. A companion left behind in an event folder's taxonomy subdir
       follows the representative the grouper moved into a sibling sub-event,
       matched on capture time because the representative has been renamed
       since.
    5. ``place_companions``, over the **whole target at once** -- gather every
       subject and every companion, then distribute. A sidecar goes into the
       ``__EXIF`` directly inside the folder holding its subject (X10), a
       preview into that folder's ``__PREVIEWS`` (X13), matched on name because
       a companion carries its subject's full name (X1).
    6. Generate a canonical sidecar from every RAW genuinely still uncovered
       after historical stem/case matching, using ExifTool (X14).
    7. Extract the video of every motion photo that has none filed beside it
       yet, into ``__VIDEOS_EXTRACTED`` (X16). A dry run reports them.

    The order is the dependency order. Parking is normalized first, then
    legacy migration gives every later pass one set of folder names.
    Reconciliation next moves *subjects*: a RAW still in the wrong event folder
    has no business having its sidecar placed beside it yet. Placement is last,
    once every file is in the folder it belongs to.
    """
    config = canonicalise._config()
    move = archive_mover(run)
    checksum = archive_checksum(run)
    run.planned = []
    run.planned_removals = []
    run.planned_generations = []
    run.planned_video_sidecars = []
    run.planned_extractions = []
    parking_report = hoist_nested_parking(run, move)
    folders = dated_folders(run)
    if not folders and not parking_report.misplaced:
        run.report("ok", "No dated folder found; nothing to reconcile.")
        return 0

    migration = matching.MigrationReport()
    video_migration = legacy_videos.VideoMigrationReport()
    companions = matching.ReconcileReport()
    placement = matching.PlacementReport()

    run.report(
        "bold",
        "%s %d live dated folder(s) in %d tree(s)"
        % (label, len(folders), len(run.trees)),
    )

    def log(message):  # the matching engine's own
        run.report("dim", "  %s" % message.strip(), speaker=False)

    # 2 -- drain legacy videos before companion placement indexes subjects.
    video_folders = legacy_videos.legacy_video_folders(folders, config)
    if video_folders:
        exiftool = exif_sidecars.exiftool_command(config, REPO_ROOT)

        def inspect_video(video):
            return exif_sidecars.read_metadata_text(video, exiftool)

        try:
            video_migration = legacy_videos.migrate_legacy_videos(
                video_folders,
                config,
                lambda folder: duplicates_folder(folder, run, config),
                inspect_video,
                log,
                move=move,
                checksum=checksum,
                write_sidecar=archive_sidecar_writer(run),
            )
        except Exception as error:
            run.report(FAILED, "  ! migrating legacy videos failed: %r" % error)
            run.flag(
                RECONCILE_ERRORS,
                run.target,
                "migrating legacy videos failed: %r" % error,
            )
            video_migration.errors += 1

        # All recognized companions travel in the same operation. Park the
        # shell now, before generic reconciliation prunes empty taxonomy dirs.
        legacy_videos.park_empty_legacy_video_folders(
            video_folders, video_migration, log, move=move, dry_run=not run.apply
        )

    # 3 -- the legacy containers. Found by the same walk that indexes the tree,
    # so this asks for an index first and then acts on what it named.
    survey = matching.survey_trees(run.trees, config, log)
    if survey.legacy_containers:
        try:
            migration.merge(
                matching.migrate_legacy_containers(
                    survey.legacy_containers,
                    config,
                    lambda folder: duplicates_folder(folder, run, config),
                    log,
                    move=move,
                    checksum=checksum,
                )
            )
        except Exception as error:
            run.report(FAILED, "  ! migrating legacy containers failed: %r" % error)
            run.flag(
                RECONCILE_ERRORS,
                run.target,
                "migrating legacy containers failed: %r" % error,
            )
            migration.errors += 1

    # 4 -- companions after their representative, per event folder.
    for folder in folders:

        def folder_log(message, folder=folder):  # the matching engine's own
            run.report(
                "dim", "  %s: %s" % (folder.name, message.strip()), speaker=False
            )

        try:
            companions.merge(
                matching.reconcile_folder(
                    folder, config, folder_log, move=move, prune=run.apply
                )
            )
        except Exception as error:  # never abandon the rest of the tree
            run.report(FAILED, "  ! reconciling %s failed: %r" % (folder.name, error))
            run.flag(RECONCILE_ERRORS, folder, "reconciling failed: %r" % error)
            companions.errors += 1

    # 5 -- placement, over every tree at once so a sidecar stranded anywhere in
    # the target can still find its subject.
    try:
        placement.merge(
            matching.place_companions(
                run.trees,
                config,
                lambda folder: duplicates_folder(folder, run, config),
                log,
                move=move,
                checksum=checksum,
                prune=run.apply,
            )
        )
    except Exception as error:
        run.report(FAILED, "  ! placing companions failed: %r" % error)
        run.flag(RECONCILE_ERRORS, run.target, "placing companions failed: %r" % error)
        placement.errors += 1

    # 6 -- only genuinely uncovered RAW media reach generation.
    generated_raw_sidecars, generation_errors = generate_missing_raw_sidecars(
        run, placement, config, move
    )

    # 7 -- last, so a stranded extraction has already been moved to its still.
    extracted_videos, extraction_errors = extract_missing_embedded_videos(run, config)

    # Only genuinely uncovered media remain here. Historical stem-form and
    # case-variant sidecars were resolved above; RAWs successfully generated
    # here have also been removed from the audit.
    for media in placement.missing_sidecars:
        run.report("dim", "  - %s has no sidecar" % media)

    if not run.apply:
        for source, target in run.planned:
            run.report("dim", move_pair(source, target))

    if migration.seen:
        run.report("bold", "\nLegacy containers: %s" % migration.summary())
    if video_migration.seen:
        run.report("bold", "\nLegacy videos: %s" % video_migration.summary())
    run.report(
        "bold", "\nCompanions following their representative: %s" % companions.summary()
    )
    run.report("bold", "Companion placement (X10/X13): %s" % placement.summary())
    run.report("dim", "%d media file(s) indexed" % placement.media)

    # Everything the run saw and did not settle, gathered where it can be read
    # rather than scrolled back to.
    run.non_compliant.extend(placement.non_compliant)
    for path, key in survey.legacy_containers:
        if key is None:
            run.non_compliant.append(
                (
                    path,
                    "legacy container with no modern equivalent; "
                    "its contents are a decision for a person",
                )
            )

    wants_a_look = [
        (text, value)
        for text, value in (
            ("with DIFFERENT bytes at the destination", placement.parked_differing),
            ("with no subject anywhere", placement.orphaned),
            ("whose subject is ambiguous", placement.ambiguous),
            ("media with no sidecar", placement.media_without_sidecar),
            ("errors", placement.errors),
        )
        if value
    ]
    if placement.needs_attention:
        run.report(
            "warn",
            "\n%d thing(s) want a look: %s"
            % (
                placement.needs_attention,
                ", ".join("%d %s" % (value, text) for text, value in wants_a_look),
            ),
        )
        # Counts, not paths: what the engine knows about each of these is in
        # its own per-file report, and repeating that here would bury the one
        # thing the end of the run is for -- that something is waiting.
        #
        # A media file with no sidecar is not flagged. It is reported, dim,
        # where it is found, and it is the ordinary state of most of an
        # archive that predates sidecars -- flagging it would put a red count
        # on every run for something nobody is going to act on folder by
        # folder. The four that are flagged are the ones where this tool
        # deliberately declined to guess.
        for text, value in wants_a_look:
            if text == "media with no sidecar":
                continue
            run.flag(WANTS_A_LOOK, "%d %s" % (value, text), "under %s" % run.target)

    if not run.apply and (
        run.planned
        or run.planned_removals
        or run.planned_generations
        or run.planned_video_sidecars
        or run.planned_extractions
    ):
        if run.planned_removals:
            pending = "%d path(s) to move and %d empty parking shell(s) to remove" % (
                len(run.planned),
                len(run.planned_removals),
            )
        else:
            pending = "%d file(s) to move" % len(run.planned)
        if run.planned_generations:
            pending += "; %d RAW sidecar(s) to generate" % len(run.planned_generations)
        if run.planned_video_sidecars:
            pending += "; %d video sidecar(s) to generate" % len(
                run.planned_video_sidecars
            )
        if run.planned_extractions:
            pending += "; %d embedded video(s) to extract" % len(
                run.planned_extractions
            )
        run.report("ok", "\n%s. Nothing was changed. Re-run with --apply." % pending)

    run.journal.write(
        "reconcile",
        folders=len(folders),
        legacy_renamed=migration.renamed,
        legacy_merged=migration.merged,
        legacy_files_moved=migration.files_moved,
        legacy_parked=migration.parked,
        companions_moved=companions.moved,
        companions_left=companions.left_behind,
        placed=placement.moved,
        placed_across_folders=placement.across_folders,
        parked_duplicate=placement.parked_duplicate,
        parked_differing=placement.parked_differing,
        orphaned=placement.orphaned,
        ambiguous=placement.ambiguous,
        media=placement.media,
        media_without_sidecar=placement.media_without_sidecar,
        raw_sidecars_generated=generated_raw_sidecars,
        embedded_videos_extracted=extracted_videos if run.apply else 0,
        embedded_videos_pending=0 if run.apply else extracted_videos,
        legacy_video_folders=video_migration.folders,
        legacy_videos_moved_up=video_migration.moved_up,
        legacy_videos_named_from_metadata=(video_migration.named_from_metadata),
        legacy_videos_unresolved=video_migration.unresolved,
        legacy_video_companions_moved=(video_migration.companions_moved),
        legacy_video_sidecars_created=(video_migration.sidecars_created),
        legacy_video_empty_folders_parked=(video_migration.empty_folders_parked),
        nested_parking_areas=parking_report.misplaced,
        parking_entries_hoisted=parking_report.entries_moved,
        parking_shells_removed=parking_report.shells_removed,
        non_compliant=len(placement.non_compliant),
        errors=(
            companions.errors
            + placement.errors
            + migration.errors
            + parking_report.errors
            + video_migration.errors
            + generation_errors
            + extraction_errors
        ),
    )

    if (
        companions.errors
        or placement.errors
        or migration.errors
        or parking_report.errors
        or video_migration.errors
        or video_migration.left
    ):
        return 1
    if generation_errors or extraction_errors:
        return 1
    if not run.apply and (
        run.planned
        or run.planned_removals
        or run.planned_generations
        or run.planned_video_sidecars
        or run.planned_extractions
    ):
        return 1
    return 0
