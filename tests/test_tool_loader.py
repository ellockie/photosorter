"""``tools/tool_loader.py`` is the one way a tool reaches the rest of the repo (T8).

Five tools used to carry their own copy of "load a module by file path" or "stub
``src`` so its ``__init__`` stays unrun", and they had already begun to differ
(one raised ``SystemExit`` with its own message, two re-derived the repo root
differently). Nothing but this test stops a sixth tool writing a seventh copy.
"""

import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOLS = REPO_ROOT / "tools"

sys.path.insert(0, str(TOOLS))
import tool_loader  # noqa: E402


def _tool_sources():
    return sorted(path for path in (*TOOLS.glob("*.py"), *(TOOLS / "restructure").glob("*.py"))
                  if path.name != "tool_loader.py")


def test_no_tool_carries_its_own_loader():
    assert len(_tool_sources()) > 10, "the tools folder has moved"
    offenders = [
        path.name for path in _tool_sources()
        if any(spelling in path.read_text(encoding="utf-8")
               for spelling in ("spec_from_file_location", "ModuleSpec(", "module_from_spec("))]
    assert not offenders, "load through tool_loader instead: %s" % offenders


def test_the_repo_root_is_this_repo():
    assert tool_loader.REPO_ROOT == REPO_ROOT
    assert (tool_loader.REPO_ROOT / "ARCHIVE_STANDARD.md").is_file()


def test_a_module_loads_by_path_without_its_package(tmp_path):
    module_file = tmp_path / "standalone.py"
    module_file.write_text("ANSWER = 42\n", encoding="utf-8")
    loaded = tool_loader.load_by_path("standalone_for_test", module_file)
    assert loaded.ANSWER == 42
    assert "standalone_for_test" not in sys.modules


def test_a_path_that_is_not_a_module_stops_the_tool(tmp_path):
    not_python = tmp_path / "notes.txt"
    not_python.write_text("x", encoding="utf-8")
    with pytest.raises(SystemExit, match="Cannot load"):
        tool_loader.load_by_path("notes", not_python)


def test_stubbing_leaves_an_already_imported_package_alone():
    # Whatever is registered -- the real package, or a stub an earlier tool set --
    # is what stays: a second call must never swap it for a fresh stub.
    tool_loader.stub_src_packages()
    before = {name: sys.modules[name] for name, _ in tool_loader.SRC_PACKAGES}
    tool_loader.stub_src_packages()
    assert all(sys.modules[name] is module for name, module in before.items())


def test_a_bare_interpreter_imports_a_leaf_without_the_stage_package():
    """The reason the loader exists: no stage, exiftool or FastAPI comes in behind it."""
    probe = (
        "import sys\n"
        "sys.path.insert(0, 'tools')\n"
        "from tool_loader import import_src\n"
        "engine = import_src('src.pipeline_stages.companion_matching')\n"
        "assert hasattr(engine, 'place_companions')\n"
        "heavy = [name for name in ('exiftool', 'fastapi', 'uvicorn', 'pandas', "
        "'src.pipeline_stages.default', 'src.core') if name in sys.modules]\n"
        "assert not heavy, heavy\n"
    )
    result = subprocess.run([sys.executable, "-c", probe], cwd=REPO_ROOT,
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
