"""The run: the step table, the ``Run`` every step is handed, the command line, ``main``.
"""

import argparse
import datetime
import os
import sys
from pathlib import Path

from .base import (
    ALL_YEARS, CONFIRM_WORD, FAILED, OK, PENDING, SKIPPED, TO_SPLIT_MARKER, canonicalise,
    colourise, extended_path,
)
from .console import (
    GLYPH_WIDTH, STEP_VERDICT_ITEMS, banner, frame, glyph, line, speak,
)
from .issues import (
    FILES_LOST, NON_COMPLIANT, STEPS_FAILED, group_issues, issue_body,
)
from .targets import (
    resolve_run_target, scan_roots, years_to_run,
)
from .journal import (
    Journal,
)
from .grouping_step import (
    find_to_split_folders, partition_groupable, report_passed_over, step_group,
)
from .reconcile_step import (
    step_reconcile,
)
from .canonicalise_step import (
    step_canonicalise,
)
from .group_markers import (
    step_group_markers,
)
from .compliance_step import (
    step_standard_check, step_standard_fix,
)
from .retime_step import (
    step_retime,
)

# --------------------------------------------------------------------------
# The run
# --------------------------------------------------------------------------

# number, title, action, and the step this one repeats (None for a first pass).
#
# A repeat exists to clean up after the step between the two -- the grouper. In
# a dry run the grouper never opens, so nothing has changed between the passes
# and the second would print the first's report word for word. Those are
# skipped, with a line saying why, unless asked for on their own.
STEPS = (
    (0, "Re-time shots against timezone.json", step_retime, None),
    (
        1,
        "Canonicalise names and park the empty",
        lambda run: step_canonicalise(run, "Canonicalising"),
        None,
    ),
    (
        2,
        "Reunite companions and sidecars",
        lambda run: step_reconcile(run, "Reconciling"),
        None,
    ),
    (3, "Group the %s folders" % TO_SPLIT_MARKER, step_group, None),
    (
        4,
        "Reunite companions and sidecars again",
        lambda run: step_reconcile(run, "Reconciling (again)"),
        2,
    ),
    (
        5,
        "Canonicalise names and park again",
        lambda run: step_canonicalise(run, "Canonicalising (again)"),
        1,
    ),
    (6, "Mark and time the groups", step_group_markers, None),
    (7, "Check compliance with the archive standard", step_standard_check, None),
    (8, "Fix compliance with the archive standard", step_standard_fix, None),
)


def step_header(number, title, colour):
    """Open each step with a frame, so the run reads as a run of steps."""
    print()
    frame(None, [line("bold", "STEP %d -- %s" % (number, title))], "bold", colour)


def report_step_verdict(run, number, title, outcome, colour):
    """Close each step with the one thing that decides what happens next.

    A step prints hundreds of lines and whether it left anything for a person
    is not one of them -- it is spread through them. So every step ends in a
    frame of its own: green when it left nothing, red when it did, naming what
    it flagged rather than making anybody scroll back through the report to
    find out.

    Only the step's own flags, and only the first ``STEP_VERDICT_ITEMS`` of
    each kind: the end-of-run block is where the full list lives, and a step
    that flagged four hundred folders must not push its own headline off the
    screen.
    """
    flags = [entry for entry in run.issues if entry[0] == number]
    if not flags:
        if outcome == OK:
            key, headline = "ok", "%s STEP %d OK -- nothing to address." % (
                glyph("tick"),
                number,
            )
        elif outcome == PENDING:
            key, headline = "warn", (
                "%s STEP %d -- changes pending, nothing to address."
                % (glyph("warn"), number)
            )
        else:
            key, headline = FAILED, (
                "%s STEP %d FAILED -- see its report "
                "above." % (glyph("cross"), number)
            )
        print()
        frame(None, [line(key, headline)], key, colour)
        return

    groups = group_issues(flags, limit=STEP_VERDICT_ITEMS)
    total = sum(len(items) + hidden for _heading, items, hidden in groups)
    lines = [
        line(
            FAILED,
            "%s STEP %d LEFT %d THING(S) TO ADDRESS" % (glyph("cross"), number, total),
        ),
        line("dim", ""),
    ] + issue_body(groups, notes=False)
    print()
    frame("STEP %d -- %s" % (number, title), lines, FAILED, colour, closed=False)


def report_run_issues(run, outcomes, colour):
    """Everything the whole run left for a person, in one framed block.

    Two sources: what the steps flagged as they went, and the steps that did
    not finish. Printed once, in full, in red, immediately before the summary
    -- because a finding that has to be scrolled back to has not been
    reported.

    Returns how many there were, which is what the summary's verdict turns on.
    """
    flags = list(run.issues)
    flags += [
        (None, STEPS_FAILED, "Step %d -- %s" % (number, title), None)
        for number, title, outcome in outcomes
        if outcome == FAILED
    ]
    groups = group_issues(flags)
    if not groups:
        return 0
    total = sum(len(items) for _heading, items, _hidden in groups)
    print()
    frame(
        "ISSUES TO ADDRESS  (%d)" % total,
        issue_body(groups),
        FAILED,
        colour,
        closed=False,
    )
    return total


def report_summary(run, outcomes, worst, issues, colour):
    """The last thing printed: what each step did, then the verdict.

    Deliberately after the issues rather than before them. The summary is the
    shape of the run and the issues are the work still to do, and whichever is
    printed last is the one that is still on the screen when the run ends.
    """
    lines = []
    for number, title, outcome in outcomes:
        key = {OK: "ok", PENDING: "warn", SKIPPED: "dim"}.get(outcome, FAILED)
        mark = {OK: glyph("tick"), PENDING: glyph("warn"), SKIPPED: ""}.get(
            outcome, glyph("cross")
        )
        mark = mark.ljust(GLYPH_WIDTH)
        text = "%s %-8s %d. %s" % (mark, outcome, number, title)
        lines.append(
            line(
                key,
                text,
                colourise("%s %-8s " % (mark, outcome), key, colour)
                + colourise(
                    "%d. %s" % (number, title),
                    "dim" if outcome == SKIPPED else "bold",
                    colour,
                ),
            )
        )
    if run.journal.path is not None:
        lines.append(line("dim", ""))
        lines.append(line("dim", "Journal: %s" % run.journal.path))

    print()
    frame(
        "SUMMARY  (%s)" % ("applied" if run.apply else "dry run"), lines, "bold", colour
    )

    if any(heading == FILES_LOST for _step, heading, _item, _note in run.issues):
        # Ahead of the issue count, because "3 issues to address" is the
        # verdict a naming problem gets and this is not one. The run stopped,
        # a file is gone, and the next thing to happen is a restore -- so that
        # is what the last box on the screen says.
        banner(
            "%s  FILES WENT MISSING  %s" % (glyph("cross"), glyph("cross")),
            "The run stopped. Recover them before anything touches this tree.",
            FAILED,
            colour,
        )
    elif issues:
        banner(
            "%s  %d ISSUE(S) TO ADDRESS  %s" % (glyph("cross"), issues, glyph("cross")),
            "Listed in the block above. None of them was fixed for you.",
            FAILED,
            colour,
        )
    elif worst >= 2:
        banner(
            "%s  RUN STOPPED  %s" % (glyph("cross"), glyph("cross")),
            "A step could not run; the steps after it never started.",
            FAILED,
            colour,
        )
    elif worst == 1 and not run.apply:
        banner(
            "%s  DRY RUN -- CHANGES PENDING  %s" % (glyph("warn"), glyph("warn")),
            "Nothing was changed. Re-run with --apply.",
            "warn",
            colour,
        )
    elif worst == 1:
        banner(
            "%s  CHANGES PENDING  %s" % (glyph("warn"), glyph("warn")),
            "Re-run to carry on where this one stopped.",
            "warn",
            colour,
        )
    else:
        banner(
            "%s  ALL CLEAR  %s" % (glyph("tick"), glyph("tick")),
            "Every step finished and nothing is left to address.",
            "ok",
            colour,
        )


def report_years_summary(results, worst, applying, colour):
    """The last thing a ``--year ALL`` run prints: one row per year (PS-6).

    Each year has already closed with a summary and a verdict of its own,
    hundreds of lines back. This is the one frame that answers "and how did the
    archive do", naming the years that still want work rather than leaving the
    last year's banner standing for all of them.

    ``results`` is ``(year_name, exit_code, issue_count)`` per year, in the
    order they ran.
    """
    lines = []
    for year, code, issues in results:
        outcome = {0: OK, 1: PENDING}.get(code, FAILED)
        key = {OK: "ok", PENDING: "warn"}.get(outcome, FAILED)
        mark = {OK: glyph("tick"), PENDING: glyph("warn")}.get(
            outcome, glyph("cross")
        ).ljust(GLYPH_WIDTH)
        note = "%d issue(s)" % issues if issues else ""
        text = "%s %-8s %s   %s" % (mark, outcome, year, note)
        lines.append(
            line(
                key,
                text,
                colourise("%s %-8s " % (mark, outcome), key, colour)
                + colourise("%s   %s" % (year, note), "bold", colour),
            )
        )

    total_issues = sum(issues for _, _, issues in results)
    print()
    frame(
        "ALL YEARS  (%s)" % ("applied" if applying else "dry run"),
        lines,
        "bold",
        colour,
    )

    unfinished = [year for year, code, _ in results if code]
    if total_issues:
        banner(
            "%s  %d ISSUE(S) ACROSS %d YEAR(S)  %s"
            % (
                glyph("cross"),
                total_issues,
                len([year for year, _, issues in results if issues]),
                glyph("cross"),
            ),
            "Listed under each year above. None of them was fixed for you.",
            FAILED,
            colour,
        )
    elif worst >= 2:
        banner(
            "%s  RUN STOPPED  %s" % (glyph("cross"), glyph("cross")),
            "A step could not run in: %s." % ", ".join(unfinished),
            FAILED,
            colour,
        )
    elif worst == 1 and not applying:
        banner(
            "%s  DRY RUN -- CHANGES PENDING  %s" % (glyph("warn"), glyph("warn")),
            "Nothing was changed. Re-run with --apply. Pending: %s."
            % ", ".join(unfinished),
            "warn",
            colour,
        )
    elif worst == 1:
        banner(
            "%s  CHANGES PENDING  %s" % (glyph("warn"), glyph("warn")),
            "Re-run to carry on. Still pending: %s." % ", ".join(unfinished),
            "warn",
            colour,
        )
    else:
        banner(
            "%s  ALL CLEAR -- %d YEAR(S)  %s"
            % (glyph("tick"), len(results), glyph("tick")),
            "Every step finished in every year and nothing is left to address.",
            "ok",
            colour,
        )


def confirm(question, assume_yes, colour, report):
    """Ask, and mean it: only the confirmation word is a yes.

    ``--yes`` is for an unattended run and is the only way past this with no
    terminal attached -- a script that piped its way through a confirmation
    would make the confirmation decorative.

    Module-level rather than a method because a ``--year ALL`` run has to ask
    its network question once, before the first year's ``Run`` exists: asking
    per year would train the answer out of somebody by the third prompt.
    """
    if assume_yes:
        return True
    if not (sys.stdin and sys.stdin.isatty()):
        report(
            FAILED,
            "No terminal to confirm at. Re-run from a "
            "console, or pass --yes for an unattended run.",
        )
        return False
    print(speak("\n" + question, "bold", colour))
    try:
        answer = input("Type %s to continue: " % CONFIRM_WORD)
    except (EOFError, KeyboardInterrupt):
        print()
        return False
    return answer.strip() == CONFIRM_WORD


class Run:
    """Everything the steps share: the target, the switches, the reporting."""

    def __init__(self, args, target, trees, colour):
        self.target = target
        self.trees = trees
        # The arguments themselves, for what must outlive one year's run: a
        # "yes to all" given while re-timing 2019 still holds in 2020.
        self.args_holder = args
        self.apply = args.apply
        self.quiet = args.quiet
        self.colour = colour
        self.assume_yes = args.yes
        self.allow_network_tool = args.allow_network_tool
        self.max_folders = args.max_folders
        self.open_all = args.open_all
        self.video_times = getattr(args, "video_times", None)
        # The extension sets that say what counts as an image or a video, read
        # once from the same config the pipeline uses.
        self.grouping_settings = canonicalise.GroupingSettings(canonicalise._config())
        # Where a dry run's reconcile step collects the moves it would make.
        self.planned = []
        self.planned_removals = []
        self.planned_generations = []
        self.planned_extractions = []
        # And where a dry run's canonicalise step collects the empty folders it
        # would park -- kept apart from ``planned`` so the reconcile step's
        # "N file(s) to move" still counts only files (H4).
        self.planned_parkings = []
        # Folders that fit none of the shapes the standard allows, gathered as
        # the run goes and printed together at the end (in red) rather than
        # scrolling past in the middle of a rename report.
        self.non_compliant = []
        # Everything a person has to act on, tagged with the step that found
        # it: ``(step, heading, item, note)``. Each step closes with its own
        # share of these and the run closes with all of them.
        self.issues = []
        # Set by the run loop around each step's action, so a flag raised deep
        # inside a step knows which step's verdict it belongs in.
        self.current_step = None
        self.journal = Journal(None)

    def report(self, key, message, speaker=True):
        """Print one line of the run's report.

        ``speaker=False`` for a line relayed from a tool this one called: it
        keeps that tool's own words and colours and takes no tag, which is
        what makes the tagged lines mean anything.
        """
        if self.quiet and key not in ("warn", "bold", FAILED):
            return
        print(
            speak(message, key, self.colour)
            if speaker
            else colourise(message, key, self.colour)
        )

    def flag(self, heading, item, note=None):
        """Keep something for the step's verdict and the end-of-run block.

        The step has already reported it in place, where it will scroll past.
        This is the copy that does not: see ``group_issues``, which is what
        both frames are built from. Deduplicated per step, so one walk that
        meets the same refused junction twice states it once.
        """
        entry = (self.current_step, heading, str(item), note)
        if entry not in self.issues:
            self.issues.append(entry)

    def confirm(self, question):
        """Ask, and mean it: only the confirmation word is a yes."""
        return confirm(question, self.assume_yes, self.colour, self.report)


def selected_steps(text):
    """``--steps 1,3`` -> the step numbers to run, in their fixed order."""
    numbers = [number for number, _, _, _ in STEPS]
    if not text:
        return numbers
    wanted = set()
    for piece in text.replace(" ", "").split(","):
        if not piece:
            continue
        if not piece.isdigit() or int(piece) not in numbers:
            raise argparse.ArgumentTypeError(
                "%r is not a step number (0-%d)" % (piece, len(STEPS) - 1)
            )
        wanted.add(int(piece))
    # Fixed order regardless of how they were typed: "3,1" still canonicalises
    # before it canonicalises again.
    return [number for number in numbers if number in wanted]


def year_argument(text):
    """``--year`` -> a year number, or ``ALL_YEARS`` for every year (PS-6).

    Case-insensitive on the word alone: a year is digits, so nothing else can
    be mistaken for it, and "all" typed in a hurry is not worth a refusal.
    """
    if text.strip().upper() == ALL_YEARS:
        return ALL_YEARS
    try:
        return int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(
            "%r is neither a year nor %s" % (text, ALL_YEARS)
        )


def build_parser():
    parser = argparse.ArgumentParser(
        prog="restructure_archive",
        description="Bring an existing photo archive onto the current naming "
        "and structure conventions.",
        epilog="Nothing is changed without --apply.",
    )
    parser.add_argument(
        "target",
        nargs="?",
        default=None,
        help="year tree, archive root, or any folder inside "
        r"one; local or UNC (default: <root_folder>\<year>)",
    )
    parser.add_argument(
        "--year",
        type=year_argument,
        default=canonicalise.DEFAULT_YEAR,
        metavar="YYYY|" + ALL_YEARS,
        help="year tree to work on, under the configured root "
        "or under an explicitly named root; %s runs every year "
        "the root holds, oldest first, one run each "
        "(default: %%(default)s)" % ALL_YEARS,
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="make the changes; without it this only reports",
    )
    parser.add_argument(
        "--steps",
        default=None,
        metavar="N[,N...]",
        help="run only these steps (default: all of 0-%d)" % (len(STEPS) - 1),
    )
    parser.add_argument(
        "--from",
        dest="retime_from",
        default=None,
        metavar="YYYY-MM-DD",
        help="step 0: only re-time shots whose camera reading is on or after this day",
    )
    parser.add_argument(
        "--to",
        dest="retime_to",
        default=None,
        metavar="YYYY-MM-DD",
        help="step 0: only re-time shots whose camera reading is on or before this day",
    )
    parser.add_argument(
        "--list-to-split",
        action="store_true",
        help="list the folders step 2 would open, and stop",
    )
    parser.add_argument(
        "--open-all",
        action="store_true",
        help="open every marked folder, including those with "
        "no image or video at their top level for the "
        "grouper to show",
    )
    parser.add_argument(
        "--max-folders",
        type=int,
        default=None,
        help="open the grouper on at most this many folders "
        "(default: screenshot_grouping.max_folders, "
        "0 for no limit)",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="answer every confirmation; for unattended runs",
    )
    parser.add_argument(
        "--video-times", default=None, metavar="JSON",
        help="human decisions for V11: JSON mapping archive-relative video paths to ISO capture times",
    )
    parser.add_argument(
        "--force-target",
        action="store_true",
        help="work on a target that does not look like an archive",
    )
    parser.add_argument(
        "--allow-network-tool",
        action="store_true",
        help="run the grouper even though its interpreter or "
        "project sits on a network location",
    )
    parser.add_argument(
        "--keep-drive-letter",
        action="store_true",
        help="do not pin a mapped network drive to its UNC",
    )
    parser.add_argument(
        "--journal",
        default=None,
        help="where to record what an applied run did "
        "(default: a dated file in the target's __LOGS)",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="only print each step's headline and summary",
    )
    parser.add_argument("--no-colour", action="store_true")
    return parser


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    args = build_parser().parse_args(argv)
    # Which of the two ways the year arrived matters: an explicit --year
    # alongside an explicitly named root means "that year of that archive",
    # while the default year must not silently redirect a named target.
    args.year_given = any(
        item == "--year" or item.startswith("--year=") for item in argv
    )
    colour = not args.no_colour and sys.stdout.isatty()

    def report(key, message):
        if args.quiet and key not in ("warn", "bold", FAILED):
            return
        print(speak(message, key, colour))

    try:
        steps = selected_steps(args.steps)
    except argparse.ArgumentTypeError as error:
        print(speak("Bad --steps: %s" % error, FAILED, colour))
        banner(
            "%s  NOTHING RAN  %s" % (glyph("cross"), glyph("cross")),
            "Bad --steps. Nothing was changed.",
            FAILED,
            colour,
        )
        return 2

    target, error = resolve_run_target(args, report)
    if error:
        print(speak(error, FAILED, colour))
        banner(
            "%s  NOTHING RAN  %s" % (glyph("cross"), glyph("cross")),
            "The target was refused. Nothing was changed.",
            FAILED,
            colour,
        )
        return 2

    if args.max_folders is None:
        args.max_folders = (
            canonicalise._config().get("screenshot_grouping", {}).get("max_folders", 0)
            or 0
        )

    if args.year != ALL_YEARS:
        return run_one_target(args, target, steps, colour, report)[0]

    years, error = years_to_run(target, report)
    if error:
        print(speak(error, FAILED, colour))
        banner(
            "%s  NOTHING RAN  %s" % (glyph("cross"), glyph("cross")),
            "The target was refused. Nothing was changed.",
            FAILED,
            colour,
        )
        return 2

    # Asked once, at the root, rather than once per year: a prompt somebody
    # meets seven times in a row is a prompt they stop reading.
    if args.apply and canonicalise.drive_is_network(target):
        if not confirm(
            "This will rename files on a NETWORK location, across %d year "
            "tree(s):\n    %s" % (len(years), target),
            args.yes,
            colour,
            report,
        ):
            print(speak("Not confirmed; nothing was changed.", "warn", colour))
            banner(
                "%s  NOTHING RAN  %s" % (glyph("warn"), glyph("warn")),
                "Not confirmed. Nothing was changed.",
                "warn",
                colour,
            )
            return 2
        args.network_confirmed = True

    results = []
    for number, year_tree in enumerate(years, start=1):
        print()
        frame(
            None,
            [
                line(
                    "bold",
                    "YEAR %s  (%d of %d)" % (year_tree.name, number, len(years)),
                )
            ],
            "bold",
            colour,
            heavy=True,
        )
        # A year that stops does not stop the ones after it. They are separate
        # trees with separate journals, and a grouper that failed to launch in
        # 2019 says nothing about whether 2024 has anything to do.
        code, issues = run_one_target(args, year_tree, steps, colour, report)
        results.append((year_tree.name, code, issues))

    worst = max((code for _, code, _ in results), default=0)
    report_years_summary(results, worst, args.apply, colour)
    return worst


def run_one_target(args, target, steps, colour, report):
    """``(exit_code, issue_count)``: one target, its steps, its own summary.

    Split out of ``main`` for ``--year ALL``, which is this function in a loop
    (PS-6). The issue count travels back with the code because a whole-archive
    run adds both up across its years, and only the run itself knows what one
    year found.
    """
    trees = scan_roots(target, report)
    run = Run(args, target, trees, colour)

    if args.list_to_split:
        marked = find_to_split_folders(run)
        counted, passed_over = partition_groupable(marked, run)
        for folder, images, videos in counted:
            print("%s  [i=%d v=%d]" % (folder, images, videos))
        report_passed_over(run, passed_over)
        # A listing stops before the first step, so it never reaches the
        # summary -- but "how many, and is any of it a problem" is the same
        # question the end of a run answers, and it gets the same frame.
        print()
        frame(
            None,
            [
                line(
                    "bold",
                    "%d folder(s) carry the %s marker; "
                    "%d worth opening." % (len(marked), TO_SPLIT_MARKER, len(counted)),
                )
            ],
            "bold",
            colour,
        )
        if passed_over:
            frame(
                None, issue_body(group_issues(run.issues)), FAILED, colour, closed=False
            )
        return (1 if counted else 0), len(passed_over)

    report(
        "bold", "%s %s" % ("Restructuring" if args.apply else "Dry run over", target)
    )
    report("dim", "Steps: %s" % ", ".join(str(number) for number in steps))

    if args.apply:
        # A --year ALL run has already asked, once, for the whole root.
        if (
            canonicalise.drive_is_network(target)
            and not getattr(args, "network_confirmed", False)
            and not run.confirm(
                "This will rename files on a NETWORK location:\n    %s" % target
            )
        ):
            print(speak("Not confirmed; nothing was changed.", "warn", colour))
            banner(
                "%s  NOTHING RAN  %s" % (glyph("warn"), glyph("warn")),
                "Not confirmed. Nothing was changed.",
                "warn",
                colour,
            )
            return 2, 0
        stamp = canonicalise.stamps.format_stamp(datetime.datetime.now())
        # Kept in __LOGS rather than beside the media (PS-3): the same folder
        # the canonicaliser writes its own per-tree journal into.
        if args.journal:
            journal_path = Path(args.journal)
        else:
            # Under the target's own __LOGS (J1), so a --year ALL run cannot
            # interleave two years into one file however fast the trees
            # finish -- the stamp resolves only to the second. The year is in
            # the name as well, which costs nothing and keeps a journal
            # self-describing once it is copied out or pointed at by
            # --journal.
            journal_path = canonicalise.log_directory(target) / (
                "_restructure_journal_%s_%s.jsonl" % (target.name, stamp)
            )
            os.makedirs(extended_path(journal_path.parent), exist_ok=True)
        run.journal = Journal(journal_path)
        run.journal.write(
            "run_started",
            target=str(target),
            trees=[str(tree) for tree in trees],
            steps=steps,
        )

    outcomes = []
    worst = 0
    ran = set()
    for number, title, action, repeats in STEPS:
        if number not in steps:
            outcomes.append((number, title, SKIPPED))
            continue
        if not args.apply and repeats is not None and repeats in ran:
            # Nothing between the two passes changed anything, so the second
            # would report exactly what the first did.
            report(
                "dim",
                "\nSTEP %d -- %s: skipped, a dry run leaves nothing "
                "for a second pass to find (step %d already reported "
                "it)." % (number, title, repeats),
            )
            outcomes.append((number, title, SKIPPED))
            continue
        step_header(number, title, colour)
        run.current_step = number
        seen_non_compliant = len(run.non_compliant)
        code = action(run)
        # The folders the step found no shape for become flags like every
        # other finding, so one gathering serves both frames. They are still
        # kept in ``run.non_compliant`` for the journal's count.
        for path, reason in run.non_compliant[seen_non_compliant:]:
            run.flag(NON_COMPLIANT, path, reason)
        ran.add(number)
        if number == 8 and args.apply and code == 0:
            outcomes = [(n, title, OK if n == 7 and status == PENDING else status)
                        for n, title, status in outcomes]
            worst = max(({OK: 0, SKIPPED: 0, PENDING: 1, FAILED: 2}[status]
                         for _, _, status in outcomes), default=0)
        worst = max(worst, code)
        outcome = {0: OK, 1: PENDING}.get(code, FAILED)
        outcomes.append((number, title, outcome))
        report_step_verdict(run, number, title, outcome, colour)
        run.current_step = None
        if code == 2:
            # An error is a stopped run: step 3 has nothing to tidy up after a
            # step 2 that never opened anything, and step 1 failing at all
            # means the target itself is wrong.
            report(FAILED, "\nStep %d could not run; stopping here." % number)
            break

    issues = report_run_issues(run, outcomes, colour)
    if run.journal.path is not None:
        run.journal.write(
            "run_finished",
            exit_code=worst,
            non_compliant=len(run.non_compliant),
            issues=issues,
        )
    report_summary(run, outcomes, worst, issues, colour)
    return worst, issues
