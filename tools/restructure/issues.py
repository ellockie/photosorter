"""Issues -- what a run leaves for a person, gathered and shown at the end.
"""

import textwrap

from .base import (
    FAILED,
)
from .console import (
    frame_width, glyph, line,
)

# --------------------------------------------------------------------------
# Issues -- what a run leaves for a person
# --------------------------------------------------------------------------
#
# Every step reports as it goes, and every step's report scrolls. Flagging is
# what keeps a finding for the two places it will be read: the step's own
# closing frame, and the block at the end of the run. The step still reports
# it in place; the flag is what stops it being missed.
#
# A heading is a kind of problem, and its note says what the tool did about it
# -- which for all of these is "nothing", deliberately. None of them is a
# thing a tool can decide.

NON_COMPLIANT = "NON-COMPLIANT FOLDERS"
STEPS_FAILED = "STEPS THAT DID NOT FINISH"
REFUSED_PATHS = "PATHS REFUSED"
GROUPER_FAILURES = "FOLDERS THE GROUPER COULD NOT OPEN"
FILES_LOST = "FILES THAT WENT MISSING WHILE THE GROUPER WAS OPEN"
PASSED_OVER = "MARKED FOLDERS WITH NOTHING TO SHOW"
PARK_FAILURES = "EMPTY FOLDERS THAT COULD NOT BE PARKED"
RECONCILE_ERRORS = "RECONCILIATION ERRORS"
WANTS_A_LOOK = "COMPANIONS AND SIDECARS THAT WANT A LOOK"
AWAITING_A_NAME = "GROUPS NOBODY HAS NAMED"
RENAME_FAILURES = "FOLDERS THAT COULD NOT BE RENAMED"

ISSUE_NOTES = {
    FILES_LOST: "the run stopped the moment it noticed -- recover these from "
    "a backup before anything else touches the tree",
    NON_COMPLIANT: "reported, never fixed -- what to do with a folder the "
    "standard does not describe is a decision for a person",
    STEPS_FAILED: "the run stopped here; whatever follows a stopped step " "never ran",
    REFUSED_PATHS: "not followed and not read, so nothing below them was "
    "seen by this run at all",
    GROUPER_FAILURES: "the folder still carries its marker -- re-run step 3 "
    "once the grouper starts",
    PASSED_OVER: "the grouper shows a folder's top level only; --open-all "
    "opens these anyway",
    PARK_FAILURES: "the folder holds no file anywhere and is still sitting "
    "in the month",
    RECONCILE_ERRORS: "a companion or a sidecar was left exactly where it was",
    WANTS_A_LOOK: "nothing was moved on a guess -- every one of these is a "
    "judgement call",
    AWAITING_A_NAME: "their children disagree or are themselves unnamed, and "
    "a name is not this tool's to invent",
    RENAME_FAILURES: "the name on the disk still says what it said before",
}

# A lost file first, always: it is the only finding here that cannot be put
# right by running the tool again, and the only one where what to do next is
# "stop and go to a backup". Then the other failures, because they change what
# the rest of the run means; the folders the standard cannot describe last,
# because they are the only group no future step will ever settle on its own.
ISSUE_ORDER = [
    FILES_LOST,
    STEPS_FAILED,
    GROUPER_FAILURES,
    RENAME_FAILURES,
    PARK_FAILURES,
    RECONCILE_ERRORS,
    REFUSED_PATHS,
    PASSED_OVER,
    WANTS_A_LOOK,
    AWAITING_A_NAME,
    NON_COMPLIANT,
]


def group_issues(flags, limit=None):
    """``[(step, heading, item, note)]`` -> ``[(heading, items, hidden)]``.

    Deduplicated on heading and item, so a reparse point four separate walks
    all refused is one line, and ordered by ``ISSUE_ORDER``. ``limit`` caps
    each heading's list and reports how many it held back.
    """
    seen, index, headings = set(), {}, []
    for _step, heading, item, note in flags:
        key = (heading, item.casefold())
        if key in seen:
            continue
        seen.add(key)
        if heading not in index:
            index[heading] = []
            headings.append(heading)
        index[heading].append((item, note))
    headings.sort(
        key=lambda heading: (
            ISSUE_ORDER.index(heading) if heading in ISSUE_ORDER else len(ISSUE_ORDER)
        )
    )
    groups = []
    for heading in headings:
        items = index[heading]
        shown = items if limit is None else items[:limit]
        groups.append((heading, shown, len(items) - len(shown)))
    return groups


def issue_body(groups, notes=True):
    """The lines inside an issues frame: a counted heading, then its items."""
    lines = []
    for heading, items, hidden in groups:
        if lines:
            lines.append(line("dim", ""))
        lines.append(line(FAILED, "%s  (%d)" % (heading, len(items) + hidden)))
        note = ISSUE_NOTES.get(heading) if notes else None
        for index, piece in enumerate(
            textwrap.wrap(note, max(30, frame_width() - 12)) if note else []
        ):
            lines.append(
                line("dim", "    %s %s" % ("--" if index == 0 else "  ", piece))
            )
        for item, item_note in items:
            lines.append(line("warn", "    %s %s" % (glyph("dot"), item)))
            # A note may run to several lines (a paste-ready hint); each is its
            # own framed line rather than one that breaks out of the border.
            for piece in str(item_note or "").splitlines():
                lines.append(line("dim", "        %s" % piece.strip()))
        if hidden:
            lines.append(
                line(
                    "dim",
                    "    ... and %d more, listed in full at "
                    "the end of the run" % hidden,
                )
            )
    return lines
