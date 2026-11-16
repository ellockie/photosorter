"""The legacy CLI lives in ``src/legacy_cli/``, and the project has one import root.

It used to be spread over ``src/`` -- ``main.py``, ``common/``, ``constants/constants.py``,
``folder_sorter.py`` and four more -- and imported itself as ``common.common`` and
``constants.constants``, which only worked with ``src`` on ``sys.path``. The pipeline
spelled the same modules ``src.utils.checksums``. Two names for one file, two module
objects, and ``pythonpath = ["src"]`` in the test configuration to hide it.

These tests hold the arrangement: nothing imports by a bare name, the pipeline does not
depend on the legacy CLI, and the two modules both programs use need none of the legacy
CLI's configuration.
"""

import ast
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC = REPO_ROOT / "src"
LEGACY = SRC / "legacy_cli"


def _sources(root=SRC):
    return sorted(path for path in root.rglob("*.py") if "__pycache__" not in path.parts)


def _parse(path):
    try:
        return ast.parse(path.read_text(encoding="utf-8"))
    except SyntaxError:          # the two Python 2 scripts, parked in legacy_cli
        return None


def test_the_legacy_cli_has_moved():
    assert (LEGACY / "cli.py").is_file() and (LEGACY / "common" / "common.py").is_file()
    assert not (SRC / "common").exists(), "src/common/ is back"
    assert not (SRC / "constants" / "constants.py").exists()
    assert not (SRC / "utils" / "decorators.py").exists()


def test_every_import_goes_through_the_src_package():
    """No ``from common.common import``, no ``from utils.colorise import``."""
    bare = {entry.stem for entry in SRC.iterdir() if entry.suffix == ".py" or entry.is_dir()}
    bare -= {"__pycache__", "src"}
    offenders = []
    for path in _sources():
        tree = _parse(path)
        for node in ast.walk(tree) if tree else ():
            if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                if node.module.split(".")[0] in bare:
                    offenders.append("%s: from %s" % (path.relative_to(REPO_ROOT), node.module))
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.split(".")[0] in bare:
                        offenders.append("%s: import %s" % (path.relative_to(REPO_ROOT), alias.name))
    assert not offenders, "import through src.<...>: %s" % offenders


def test_the_test_configuration_no_longer_puts_src_on_the_path():
    text = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    line = next(l for l in text.splitlines() if l.startswith("pythonpath"))
    assert '"src"' not in line, line


def test_nothing_outside_the_legacy_cli_imports_it_at_load_time():
    """The pipeline does not depend on the legacy CLI; ``--cli`` reaches it lazily."""
    offenders = []
    for path in _sources():
        if LEGACY in path.parents:
            continue
        tree = _parse(path)
        for node in tree.body if tree else ():                      # top level only
            names = ([node.module] if isinstance(node, ast.ImportFrom) else
                     [a.name for a in node.names] if isinstance(node, ast.Import) else [])
            if any((name or "").startswith("src.legacy_cli") for name in names):
                offenders.append(str(path.relative_to(REPO_ROOT)))
    assert not offenders, offenders


def test_the_dashboard_entry_does_not_load_the_legacy_cli():
    probe = (
        "import sys\n"
        "sys.path.insert(0, '.')\n"
        "import src.main\n"
        "loaded = sorted(name for name in sys.modules if name.startswith('src.legacy_cli'))\n"
        "assert not loaded, loaded\n"
    )
    result = subprocess.run([sys.executable, "-c", probe], cwd=REPO_ROOT,
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("module", ["src.move_other_images", "src.other_image_classifier"])
def test_the_modules_both_programs_use_need_no_legacy_configuration(module):
    """They import the three constants from a leaf, not from the legacy module that
    refuses to load without ``PHOTO_BASE_FOLDER``."""
    probe = ("import os, sys\n"
             "os.environ.pop('PHOTO_BASE_FOLDER', None)\n"
             "sys.path.insert(0, '.')\n"
             "import %s\n"
             "assert not any(name.startswith('src.legacy_cli') for name in sys.modules)\n" % module)
    result = subprocess.run([sys.executable, "-c", probe], cwd=REPO_ROOT,
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr


def test_the_legacy_constants_re_export_the_shared_leaf():
    import os
    os.environ.setdefault("PHOTO_BASE_FOLDER", str(REPO_ROOT))
    from src.constants import camera_uploads
    from src.legacy_cli import constants
    for name in ("CAMERA_UPLOADS_PATH", "MY_CAMERA_SYMBOLS", "SUBROUTINE_LOG_INDENTATION"):
        assert getattr(constants, name) is getattr(camera_uploads, name), name


def test_the_ui_starts_without_the_legacy_environment_variable(tmp_path):
    """``--ui`` exports the chosen root itself, and loads nothing legacy to need it first."""
    probe = (
        "import os, sys\n"
        "os.environ.pop('PHOTO_BASE_FOLDER', None)\n"
        "sys.path.insert(0, '.')\n"
        "import src.main as entry\n"
        "import src.server as server\n"
        "seen = {}\n"
        "server.run_server = lambda **kw: seen.update(kw, root=os.environ.get('PHOTO_BASE_FOLDER'))\n"
        "entry.main(['--ui', '--base-folder', %r])\n"
        "assert seen['base_folder'] == seen['root'] == %r, seen\n"
        "loaded = sorted(n for n in sys.modules if n.startswith('src.legacy_cli'))\n"
        "assert not loaded, loaded\n" % (str(tmp_path), str(tmp_path))
    )
    result = subprocess.run([sys.executable, "-c", probe], cwd=REPO_ROOT,
                            capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stderr
