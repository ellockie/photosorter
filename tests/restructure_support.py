"""Shared by every ``test_restructure_*`` file: the tool, its fixtures, and the
helpers more than one of them builds archives with.

Every test passes an explicit target under ``tmp_path``. The tool's default
target is the real archive (``c:\\__PHOTOS\\2026``) and step 1 renames with bare
``os.rename``, so it is not covered by the ``src.core`` sandbox guard in
conftest: a test that omitted the target would restructure the live archive.

The grouper is faked with the running interpreter and a ``main.py`` that
appends the folder it was handed to a log, so the launch path is exercised for
real -- argument vector, working directory, exit code -- without a GUI.
"""

import importlib.util
import sys
from pathlib import Path

import pytest

TOOL_PATH = Path(__file__).resolve().parent.parent / "tools" / "restructure_archive.py"


def _load_tool():
    spec = importlib.util.spec_from_file_location("restructure_archive", TOOL_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tool = _load_tool()


# --------------------------------------------------------------------------
# Fixtures
# --------------------------------------------------------------------------

def make_archive(tmp_path, *, year="2026", ingest=True):
    """A root holding one year tree, and the out-of-scope entries beside it."""
    root = tmp_path / "__PHOTOS_BACKUP"
    month = root / year / "07. July"
    month.mkdir(parents=True)
    if ingest:
        inbox = root / "____INGEST_PIPELINE" / "INBOX"
        inbox.mkdir(parents=True)
        (inbox / "2026-07-19__21.29.04.jpg").write_bytes(b"x")
    return root


def make_event(root, name, year="2026", images=1):
    folder = root / year / "07. July" / name
    folder.mkdir(parents=True, exist_ok=True)
    for index in range(images):
        (folder / ("2026-07-15_(Wed)_08.14.0%d__f1.7.jpg" % index)).write_bytes(b"x")
    return folder


@pytest.fixture
def fake_grouper(tmp_path):
    """An installation the tool will accept, that records what it was opened on.

    ``sys.executable`` stands in for the grouper's virtualenv, so the launch is
    a real subprocess: if the argument vector or the working directory were
    wrong, the log would come back wrong or empty.
    """
    project = tmp_path / "grouper-project"
    project.mkdir()
    log = tmp_path / "opened.log"
    (project / "main.py").write_text(
        "import sys\n"
        "open(%r, 'a', encoding='utf-8').write(sys.argv[1] + '\\n')\n"
        % str(log),
        encoding="utf-8")
    return {"python": sys.executable, "project_path": str(project),
            "max_folders": 0, "_log": log}


def opened_folders(fake_grouper):
    log = fake_grouper["_log"]
    if not log.is_file():
        return []
    return [Path(line) for line in log.read_text(encoding="utf-8").splitlines() if line]


@pytest.fixture
def config(monkeypatch, fake_grouper):
    """Point the tool's config reader at the fake grouper, not config.json."""
    settings = {"screenshot_grouping": fake_grouper,
                "paths": {"root_folder": "c:\\__PHOTOS"},
                "retry": {"attempts": 1, "delay_seconds": 0},
                # Step 1 needs these to count a folder's media and date it from
                # its earliest file; without them every folder looks empty.
                "extensions": {"lossy_images": [".jpg", ".jpeg"],
                               "other_images": [".png"],
                               "raw_images": [".cr2"],
                               "videos": [".mp4", ".mov"],
                               "sidecars": ["._exif"]},
                "legacy": {"date_folder_suffix": " - 1. ######",
                           "day_boundary_time": "04.44.44"},
                # Existing reconciliation tests isolate matching/moving. Tests
                # for the new ExifTool repair explicitly enable this pass.
                "raw_sidecar_generation": {"enabled": False}}
    monkeypatch.setattr(tool.canonicalise, "_config", lambda: settings)
    # Step 0 reads the repo's timezone.json; a test archive must not be re-timed
    # by whatever the user has recorded there.
    monkeypatch.setattr(tool.retime_step, "TIMEZONE_PATH", tool.REPO_ROOT / "tests" / "fixtures" / "no_timezone.json")
    return settings


def run(*argv):
    return tool.main(list(argv))


# --------------------------------------------------------------------------
# Finding the folders to group
# --------------------------------------------------------------------------

def make_run(root, config_settings, **overrides):
    argv = [str(root)] + list(overrides.pop("argv", []))
    args = tool.build_parser().parse_args(argv)
    args.year_given = False
    for key, value in overrides.items():
        setattr(args, key, value)
    if args.max_folders is None:
        args.max_folders = 0
    trees = tool.scan_roots(root, lambda key, message: None)
    return tool.Run(args, root, trees, colour=False)


# --------------------------------------------------------------------------
# Step 6 -- mark and time the groups (ARCHIVE_STANDARD.md section 3)
# --------------------------------------------------------------------------

def make_group(root, name, children, year="2026", month="07. July"):
    """A dated parent folder holding dated children, each with stamped shots.

    ``children`` maps a child folder name to the stamps its files carry, so a
    test states exactly what the span it expects should be computed from.
    """
    parent = root / year / month / name
    parent.mkdir(parents=True, exist_ok=True)
    for child_name, file_stamps in children.items():
        child = parent / child_name
        child.mkdir(parents=True, exist_ok=True)
        for stamp in file_stamps:
            (child / ("%s__f1.7__SG23U.jpg" % stamp)).write_bytes(b"x")
    return parent
