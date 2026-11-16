"""Steps 7 and 8 -- check, then fix, compliance with the archive standard.

The inspection and the migrations live in ``tools/archive_compliance.py``; this
hands it the tool's functions and turns its failures into a reported outcome.
"""

import types

from tool_loader import load_by_path

from .base import (
    FAILED, REPO_ROOT, STANDARD_PATH,
)

# --------------------------------------------------------------------------
# Steps 7 and 8 -- compliance with the archive standard
# --------------------------------------------------------------------------

compliance = load_by_path("archive_compliance", REPO_ROOT / "tools" / "archive_compliance.py")


def _tool_api():
    """Every name the tool's modules define, as one namespace.

    ``archive_compliance`` is written against the tool as a whole -- its path
    guards, movers, name grammars and loaded engines -- and takes it as a
    parameter rather than importing it, so it can be loaded by file path. The
    runner is left out: nothing the checker needs lives there, and it imports
    this module.
    """
    from . import (
        base, console, issues, targets, journal, grouping_step, reconcile_step,
        empty_folders, canonicalise_step, group_markers,
    )
    names = {}
    for module in (base, console, issues, targets, journal, grouping_step,
                   reconcile_step, empty_folders, canonicalise_step, group_markers):
        names.update(vars(module))
    names.update(globals())
    return types.SimpleNamespace(**names)


def _standard_step(run, action):
    api = _tool_api()
    try:
        return action(api, run)
    except (OSError, ValueError, KeyError) as error:
        run.report(FAILED, "Archive standard could not be read or checked: %s" % error)
        run.flag("Archive standard", STANDARD_PATH, str(error))
        return 2


def step_standard_check(run):
    return _standard_step(run, compliance.check)


def step_standard_fix(run):
    return _standard_step(run, compliance.fix)
