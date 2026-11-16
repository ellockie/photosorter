"""Paths, outcome words, and the project modules every step is built on.

Loaded once, here, so each step module takes the same objects: the
canonicaliser, the grouper launcher, and the leaf engines of
``src/pipeline_stages`` -- reached without running that package's ``__init__``.
"""

import re
import sys
import importlib
import importlib.machinery
import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CANONICALISE_TOOL_PATH = REPO_ROOT / "tools" / "canonicalise_timestamp_names.py"
PIPELINE_STAGES_DIR = REPO_ROOT / "src" / "pipeline_stages"
GROUPER_LAUNCH_MODULE_PATH = PIPELINE_STAGES_DIR / "grouper_launch.py"
# The machine-readable half of the standard (its section 8), in its own file.
STANDARD_PATH = REPO_ROOT / "archive_standard.yaml"

# A year folder: exactly four digits and nothing else (ARCHIVE_STANDARD P2).
YEAR_FOLDER_RE = re.compile(r"^\d{4}$")

# What ``--year`` is given to mean "every year tree the root holds" (PS-6).
# A sentinel rather than a number, so ``args.year`` stays a year everywhere it
# is used as one and the whole-archive case has to be handled deliberately.
ALL_YEARS = "ALL"

# What a confirmation wants typed. A word, not "y": the point of the prompt is
# that the path printed above it has been read.
CONFIRM_WORD = "APPLY"

OK, SKIPPED, FAILED, PENDING = "OK", "SKIPPED", "FAILED", "PENDING"


def load_leaf_package():
    """Make ``src.pipeline_stages``' leaf modules importable, without its ``__init__``.

    ``companion_matching`` is the reconciliation engine, and unlike the other
    leaf modules it is not self-contained: it imports ``stamps``, ``taxonomy``
    and ``grouping_names`` the ordinary way. Loading it by bare file path would
    execute those imports, and ``src.pipeline_stages.__init__`` imports every
    pipeline stage -- exiftool, the dashboard, the converters -- which a
    maintenance tool must run without.

    So instead of loading the module out of its package, this puts a stub of
    the package in ``sys.modules`` first. The import machinery finds the parent
    already present, never runs either ``__init__``, and resolves
    ``from src.pipeline_stages.stamps import ...`` normally against the real
    file. The engine stays a plain readable module with plain imports, and this
    tool still starts on a bare interpreter.
    """
    for name, folder in (
        ("src", REPO_ROOT / "src"),
        ("src.pipeline_stages", PIPELINE_STAGES_DIR),
    ):
        if name in sys.modules:
            continue
        spec = importlib.machinery.ModuleSpec(name, None, is_package=True)
        module = importlib.util.module_from_spec(spec)
        module.__path__ = [str(folder)]
        sys.modules[name] = module
    return importlib.import_module("src.pipeline_stages.companion_matching")


def load_module(name, path):
    """Load a module by file path, without importing its package."""
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SystemExit("Cannot load %s" % path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# The canonicaliser is both step 1/3 and this tool's library of path-safety
# primitives -- extended_path, drive_is_network, resolve_target,
# walk_bottom_up, path_key, inside, is_reparse_point, colourise, and the config
# readers. One definition of each, in the tool that already had to get them
# right for the same targets.
canonicalise = load_module("canonicalise_timestamp_names", CANONICALISE_TOOL_PATH)
grouper = load_module("photosorter_grouper_launch", GROUPER_LAUNCH_MODULE_PATH)

# The companion-matching engine the pipeline stage runs, used here unchanged --
# see its module docstring, and T8. Steps 2 and 4 are this module; nothing
# about which file follows which representative is decided in this tool.
matching = load_leaf_package()
# The taxonomy folder names, read rather than spelled here (S4).
taxonomy = importlib.import_module("src.pipeline_stages.taxonomy")
# Where an emptied folder is parked, and the hoist for one sitting somewhere
# H2 does not allow (H2/H6).
parking = importlib.import_module("src.pipeline_stages.parking")
# Dependency-free ExifTool command helpers used for missing RAW sidecars (X14).
exif_sidecars = importlib.import_module("src.pipeline_stages.exiftool_sidecars")
# Finding motion photos and extracting the video they carry (X16) -- the same
# module the pipeline's embedded-video-extraction stage runs (T8).
embedded_videos = importlib.import_module("src.pipeline_stages.embedded_videos")
# The read-old/write-new migration for the legacy video container (S5/V1/V8).
legacy_videos = importlib.import_module("src.pipeline_stages.legacy_videos")
# Two shots inside one second, and what tells them from one shot saved twice
# (F9). The same module the pipeline names them with, so a name this tool
# repairs and a name the pipeline writes cannot drift apart (T8).
siblings = importlib.import_module("src.pipeline_stages.siblings")
# Pixel dimensions, and what makes one file a smaller rendering of
# another rather than merely a lighter one (F10). Shared with the
# collision resolver, which is why it is a src/utils leaf.
dimensions = importlib.import_module("src.utils.dimensions")

# The grouping marker's grammar, already loaded by the canonicaliser from
# src/pipeline_stages/grouping_names.py.
TO_SPLIT_MARKER = canonicalise.grouping.TO_SPLIT_MARKER

colourise = canonicalise.colourise
extended_path = canonicalise.extended_path
path_key = canonicalise.path_key
inside = canonicalise.inside
