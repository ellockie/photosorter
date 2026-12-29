"""The dashboard's log styling (assets/log-format.js), run with node."""

import base64
import json
import shutil
import subprocess
from pathlib import Path

import pytest

MODULE = Path(__file__).resolve().parents[1] / "src" / "pipeline" / "static" / "assets" / "log-format.js"
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")

LINES = {
    "!!! FILES WENT MISSING WHILE THE GROUPER WAS OPEN !!!": "error",
    "  ! could not launch grouper for x: boom": "error",
    ">>> GROUPING FOLDER 3 of 12 (9 left after this one): 2026-12-22_(Tue) - x": "action",
    "- left __GEOLOCATIONS/_location.json: no date+time in the filename": "warning",
    "8 folder(s) still unnamed:": "warning",
    "All 73 ingested file(s) accounted for; no zero-byte outputs.": "success",
    "... Scanning output roots | 2,143 files | 429 files/s | c:\\__PHOTOS": "progress",
    "Came in:": "heading",
    "Sorted 73 asset(s) into 6 event folder(s)": "summary",
    "time: screenshot-grouping 22h 39m (100%)": "timing",
    "-> 2026\\12. December\\2026-12-22_(Tue) - 1. ######": "item",
    "355.5 MB bytes to process": "info",
}


def run(expression, value):
    source = base64.b64encode(MODULE.read_bytes()).decode()
    script = (f"import('data:text/javascript;base64,{source}').then(m => "
              f"console.log(JSON.stringify({json.dumps(value)}.map({expression}))))")
    done = subprocess.run([NODE, "-e", script], capture_output=True, text=True,
                          encoding="utf-8", check=True)
    return json.loads(done.stdout)


def test_each_line_gets_its_kind():
    assert run("m.classifyLine", list(LINES)) == list(LINES.values())


def test_tokens_keep_the_text_and_name_the_parts():
    lines = [
        "Running C:\\Users\\a\\__Photo sorter\\exiftool.exe over 73 file(s) in 1 batch(es)",
        "Reconciled 2026-12-21_(Mon)__07.17.27 - Night clock, 7.17: moved 0, 1 representative still here",
        "... Checksumming archive | 240/6,298 files (4%) | 1.9 GB | 393 MB/s | ETA 1m 29s",
    ]
    tokens = run("m.tokenizeLine", lines)
    assert ["".join(t["text"] for t in line) for line in tokens] == lines
    named = [{t["text"]: t["type"] for t in line if t["type"]} for line in tokens]
    assert named[0]["C:\\Users\\a\\__Photo sorter\\exiftool.exe"] == "path"
    assert named[0]["73"] == "number"
    assert named[1]["2026-12-21_(Mon)__07.17.27 - Night clock, 7.17"] == "folder"
    assert named[1]["0"] == "zero"
    assert named[2] == {"240/6,298": "number", "4%": "percent", "1.9 GB": "size",
                        "393 MB/s": "rate", "ETA": "time", "1m 29s": "time"}
