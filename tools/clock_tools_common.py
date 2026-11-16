"""Shared start-up for the read-only clock tools (evidence report, visualiser).

Loads ``src``'s leaf modules without running ``src.pipeline_stages.__init__``
(which imports every pipeline stage), reads ``config.json`` with
``timezone.json`` overlaid, and scans the photo roots -- merging folders that
appear under more than one root into one entry, as the visualiser shows them.
"""

import datetime
import sys
from pathlib import Path

_TOOLS_DIR = str(Path(__file__).resolve().parent)
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)
from tool_loader import REPO_ROOT, import_src  # noqa: E402


core = import_src("src.core")
engine = import_src("src.pipeline_stages.timezone_engine")
clock_readings = import_src("src.pipeline_stages.clock_readings")


def load_config(config_path=None, timezone_path=None) -> dict:
    """``config.json`` with ``timezone.json`` overlaid -- or another timezone file, to try one out."""
    config = core.load_config(config_path)
    if timezone_path:
        import json
        data = json.loads(Path(timezone_path).read_text(encoding="utf-8"))
        for key in (*engine.TIMEZONE_KEYS, *engine.SUPERSEDED_KEYS):
            config.pop(key, None)
            if key in data:
                config[key] = data[key]
    return config


def roots_from(config: dict, given) -> list[Path]:
    """The roots to scan: those given, else every configured photo root."""
    if given:
        return [Path(root) for root in given]
    roots = core.photo_roots(config)
    return roots or [Path(config["paths"]["root_folder"])]


def parse_day(text):
    if not text:
        return None
    return datetime.datetime.fromisoformat(str(text))


MergedFolder = clock_readings.MergedFolder
scan_roots = clock_readings.scan_roots
in_range = clock_readings.in_range


def report_path(roots, years, name: str) -> Path:
    """Where a report goes: the year's ``__LOGS`` for a single year (J1), else per user."""
    stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H.%M.%S")
    if years and len(years) == 1 and roots and roots[0].exists():
        return roots[0] / str(years[0]) / clock_readings.LOGS_FOLDER / f"{name}_{stamp}.txt"
    return clock_readings.cache_path_for(Path("reports")).parent.parent / "reports" / f"{name}_{stamp}.txt"
