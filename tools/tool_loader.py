"""How a maintenance tool reaches the rest of the repo -- defined once (T8).

The tools in this folder run on a bare interpreter: no exiftool wrapper, no
FastAPI, none of what ``src.pipeline_stages`` pulls in. That package's
``__init__`` imports every pipeline stage, so ``import src.pipeline_stages.x``
would drag them all in behind the one module wanted. Two ways round it, and
this module is the only place either is written:

* ``load_by_path`` loads one self-contained module straight from its file --
  the leaf modules (``stamps``, ``grouping_names``, ``taxonomy``) and the other
  tools.
* ``import_src`` imports a module that has ordinary project imports of its own
  (``companion_matching``, ``hash_manifest``, ``timezone_engine``). It first
  puts stubs of ``src`` and ``src.pipeline_stages`` in ``sys.modules``, so the
  import machinery finds the parents already present, never runs either
  ``__init__``, and resolves ``from src.pipeline_stages.stamps import ...``
  normally against the real file.

This file is itself loaded by name, so a tool puts its own folder on
``sys.path`` before importing it::

    _TOOLS_DIR = str(Path(__file__).resolve().parent)
    if _TOOLS_DIR not in sys.path:
        sys.path.insert(0, _TOOLS_DIR)
    from tool_loader import import_src, load_by_path

It imports only the standard library.
"""

import importlib
import importlib.machinery
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# The packages that get a stub, parent first.
SRC_PACKAGES = (
    ("src", REPO_ROOT / "src"),
    ("src.pipeline_stages", REPO_ROOT / "src" / "pipeline_stages"),
)


def load_by_path(name, path):
    """Load a module by file path, without importing its package."""
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SystemExit("Cannot load %s" % path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def stub_src_packages():
    """Put empty ``src`` and ``src.pipeline_stages`` in ``sys.modules``, unless present.

    A real, already-imported package is left alone, so a tool run inside the
    test suite or alongside the application uses the genuine modules.
    """
    for name, folder in SRC_PACKAGES:
        if name in sys.modules:
            continue
        spec = importlib.machinery.ModuleSpec(name, None, is_package=True)
        module = importlib.util.module_from_spec(spec)
        module.__path__ = [str(folder)]
        sys.modules[name] = module


def import_src(dotted_name):
    """Import ``src.<...>`` with both package ``__init__`` files left unrun."""
    stub_src_packages()
    return importlib.import_module(dotted_name)
