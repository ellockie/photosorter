"""Steps 1 and 5 -- canonicalise names, then park what the pass found empty.
"""

from .base import (
    FAILED, canonicalise,
)
from .issues import (
    STEPS_FAILED,
)
from .empty_folders import (
    park_empty_dated_folders,
)

# --------------------------------------------------------------------------
# Steps 1 and 5 -- canonicalise names
# --------------------------------------------------------------------------


def step_canonicalise(run, label):
    """Canonicalise each tree, then park what that marked EMPTY (H4).

    The park is part of the step rather than a step of its own because it is
    the other half of the same finding: the canonicaliser is what establishes
    that a folder holds nothing anywhere, and a folder that holds nothing is
    not one to leave in the month for the next run to notice again.

    Returns the worst exit code of the two.
    """
    worst = 0
    for tree in run.trees:
        run.report("bold", "\n%s  %s" % (label, tree))
        # The target is already resolved -- resolving it a second time inside
        # the canonicaliser could only re-point it -- so whatever letter is
        # left is deliberately kept.
        argv = [str(tree), "--keep-drive-letter"]
        if run.apply:
            argv.append("--apply")
        if run.quiet:
            argv.append("--quiet")
        if not run.colour:
            argv.append("--no-colour")
        try:
            code = canonicalise.main(argv)
        except SystemExit as stop:  # argparse inside the tool
            code = stop.code if isinstance(stop.code, int) else 2
        except OSError as error:
            run.report(FAILED, "Canonicalise failed on %s: %s" % (tree, error))
            run.flag(STEPS_FAILED, tree, "canonicalise failed: %s" % error)
            code = 2
        run.journal.write("canonicalise", tree=str(tree), exit_code=code)
        worst = max(worst, code)
    if worst < 2:
        # A canonicalise that could not run has not established anything about
        # what these folders hold, so nothing is moved on the strength of it.
        run.report("bold", "\nParking empty folders")
        worst = max(worst, park_empty_dated_folders(run))
    return worst
