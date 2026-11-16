"""``src.core`` is a package of parts, and the one thing it must keep being is safe.

It was a single 1,900-line module. Three things hold the split together, and none
of them is a behaviour the other tests would notice breaking:

* every name a part defines is still reachable as ``src.core.<name>``;
* the parts import each other in one direction only (no cycle, no part reaching
  forward to one that needs it);
* the sandbox guard in ``conftest.py`` reaches every part that calls the file
  primitives. A part that bound ``safe_move`` before the guard was installed, and
  was missed, would let a test move a real photograph.
"""

import ast
import importlib
from pathlib import Path

import pytest

from src import core

PACKAGE = Path(core.__file__).parent
# Each part may import only from the ones listed before it.
LAYERS = ["models", "config", "fileops", "media", "context", "pipeline", "safety", "collisions"]


def _parts():
    return [path for path in sorted(PACKAGE.glob("*.py")) if path.stem != "__init__"]


def _defined(path):
    names = []
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            names.append(node.name)
        elif isinstance(node, ast.Assign):
            names += [t.id for t in node.targets if isinstance(t, ast.Name)]
    return names


def test_the_parts_are_exactly_the_layers():
    assert sorted(path.stem for path in _parts()) == sorted(LAYERS)


@pytest.mark.parametrize("path", _parts(), ids=lambda path: path.stem)
def test_every_name_a_part_defines_is_reachable_from_the_package(path):
    module = importlib.import_module("src.core." + path.stem)
    for name in _defined(path):
        assert getattr(core, name) is getattr(module, name), (path.stem, name)


def test_parts_import_only_from_earlier_parts():
    for path in _parts():
        later = set(LAYERS[LAYERS.index(path.stem):])
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("src.core."):
                target = node.module.split(".")[2]
                assert target not in later, "%s imports %s, which comes after it" % (path.stem, target)


def test_the_package_imports_no_stage_when_it_loads():
    """Stages import the core, so the core importing one at load time would be a cycle.

    ``config`` does reach ``timezone_engine`` -- but inside functions, when a
    config is read, which is after every module has finished loading.
    """
    for path in _parts():
        for node in ast.parse(path.read_text(encoding="utf-8")).body:
            if isinstance(node, ast.ImportFrom):
                assert not (node.module or "").startswith("src.pipeline_stages"), path.stem
            elif isinstance(node, ast.Import):
                assert not any(a.name.startswith("src.pipeline_stages") for a in node.names), path.stem


FILE_PRIMITIVES = ("safe_move", "safe_rename", "safe_delete")


def test_the_sandbox_guard_reaches_every_part_that_binds_a_file_primitive():
    bound = 0
    for path in _parts():
        module = importlib.import_module("src.core." + path.stem)
        for name in FILE_PRIMITIVES:
            if hasattr(module, name):
                bound += 1
                assert getattr(module, name) is getattr(core, name), (path.stem, name)
    assert bound >= 4, "fileops, media and pipeline are expected to bind them"


def test_a_part_that_moves_files_refuses_a_path_outside_the_sandbox():
    media = importlib.import_module("src.core.media")
    # conftest's RealArchiveAccess is an AssertionError; it is not imported here
    # because a second import of conftest would claim a second sandbox.
    with pytest.raises(AssertionError, match="outside the test sandbox"):
        media.safe_move(r"c:\__PHOTOS\2026\x.jpg", r"c:\__PHOTOS\2026\y.jpg")
