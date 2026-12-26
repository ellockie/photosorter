"""ExifTool extraction shared by live ingest and archive restructuring."""

import subprocess
import sys
from pathlib import Path

import pytest

from src.pipeline_stages import exiftool_sidecars
from src.pipeline_stages.exiftool_sidecars import (
    SIDECAR_SUFFIX,
    WRITE_FORMAT,
    generate_adjacent_sidecars,
)


def test_generation_uses_x1_name_and_never_requests_overwrite(tmp_path):
    raw = tmp_path / "SHOT.ARW"
    raw.write_bytes(b"raw")
    calls = []

    def fake_exiftool(command):
        calls.append(command)
        Path(str(raw) + SIDECAR_SUFFIX).write_bytes(b"metadata")

    report = generate_adjacent_sidecars(
        [raw], "exiftool.exe", runner=fake_exiftool)

    assert report.created == [Path(str(raw) + SIDECAR_SUFFIX)]
    assert report.missing == []
    assert calls == [[
        "exiftool.exe", "-a", "-u", "-g1", "-w", WRITE_FORMAT, str(raw)]]
    assert "-w!" not in calls[0]


def test_a_missing_exiftool_names_every_raw_left_without_output(tmp_path):
    first = tmp_path / "A.ARW"
    second = tmp_path / "B.CR2"
    first.write_bytes(b"a")
    second.write_bytes(b"b")
    logs = []

    def missing(_command):
        raise FileNotFoundError("not installed")

    report = generate_adjacent_sidecars(
        [first, second], "missing-exiftool", logs.append, runner=missing)

    assert report.created == []
    assert report.missing == [first, second]
    assert report.errors == 1
    assert any("not found" in line for line in logs)


# --------------------------------------------------------------------------
# Which ExifTool actually runs
# --------------------------------------------------------------------------

def test_the_bundled_exiftool_is_preferred_over_the_bare_name(tmp_path):
    """Windows searches the working directory before PATH, so a bare
    "exiftool" means "whichever copy the launch directory happened to expose".
    On this machine that is a 2015 build with no long-path support, which
    reports a 289-character file as not found -- and a sidecar never written is
    a shot with no SubSecTimeOriginal for F9 to read.
    """
    bundled = tmp_path / exiftool_sidecars.BUNDLED_EXIFTOOL
    bundled.write_bytes(b"MZ")

    assert exiftool_sidecars.exiftool_command({}, tmp_path) == str(bundled)
    assert exiftool_sidecars.exiftool_command(
        {"external_tools": {"exiftool": "exiftool"}}, tmp_path) == str(bundled)


def test_an_explicitly_configured_exiftool_still_wins(tmp_path):
    """Naming a specific binary means it, bundled copy present or not."""
    (tmp_path / exiftool_sidecars.BUNDLED_EXIFTOOL).write_bytes(b"MZ")

    assert exiftool_sidecars.exiftool_command(
        {"external_tools": {"exiftool": r"D:\tools\exiftool.exe"}},
        tmp_path) == r"D:\tools\exiftool.exe"


def test_without_a_bundled_copy_the_bare_name_is_the_fallback(tmp_path):
    """The helpers stay usable outside a checkout."""
    assert exiftool_sidecars.exiftool_command({}, tmp_path) == "exiftool"


def test_this_repo_really_does_bundle_one():
    """The preference above is worth nothing if the file is not there."""
    from src.core import project_root

    assert exiftool_sidecars.bundled_exiftool(project_root()).is_file()
    # The small launcher, so its Perl folder has to be beside it or it cannot run.
    assert (project_root() / "exiftool_files").is_dir()


# --------------------------------------------------------------------------
# How it runs: priority, and a Perl that could not start
# --------------------------------------------------------------------------

@pytest.mark.skipif(sys.platform != "win32", reason="Windows priority classes")
def test_exiftool_does_not_inherit_a_lowered_priority(tmp_path):
    """Started from a Below Normal console on a full CPU, it wrote one sidecar
    a minute and the stage looked hung."""
    out = tmp_path / "priority.txt"
    child = (
        "import ctypes, sys; k = ctypes.windll.kernel32; "
        "k.GetCurrentProcess.restype = ctypes.c_void_p; "
        "k.GetPriorityClass.argtypes = [ctypes.c_void_p]; "
        "open(sys.argv[1], 'w').write(str(k.GetPriorityClass(k.GetCurrentProcess())))"
    )
    parent = (
        "import sys; from src.pipeline_stages.exiftool_sidecars import run_exiftool; "
        "run_exiftool([sys.executable, '-c', sys.argv[1], sys.argv[2]])"
    )
    subprocess.run([sys.executable, "-c", parent, child, str(out)], check=True,
                   cwd=Path(__file__).resolve().parent.parent,
                   creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS)

    assert int(out.read_text()) == subprocess.ABOVE_NORMAL_PRIORITY_CLASS


def counting_command(tmp_path, body):
    """A stand-in ExifTool that records each start, then runs ``body``."""
    log = tmp_path / "starts.log"
    script = ("import sys; f = open(sys.argv[1], 'a+'); f.write('x'); f.seek(0); "
              "n = len(f.read()); f.close(); " + body)
    return [sys.executable, "-c", script, str(log)], log


def test_a_perl_that_could_not_start_is_tried_again(tmp_path):
    command, log = counting_command(tmp_path, "sys.exit(13 if n < 3 else 0)")
    exiftool_sidecars.run_exiftool(command, retry_seconds=0)
    assert log.read_text() == "xxx"


def test_a_perl_that_never_starts_is_an_error_in_the_end(tmp_path):
    command, log = counting_command(tmp_path, "sys.exit(13)")
    with pytest.raises(subprocess.CalledProcessError) as caught:
        exiftool_sidecars.run_exiftool(command, retry_seconds=0)
    assert caught.value.returncode == 13
    assert log.read_text() == "xxx"


def test_unreadable_files_are_not_a_reason_to_run_again(tmp_path):
    command, log = counting_command(tmp_path, "sys.exit(1)")
    with pytest.raises(subprocess.CalledProcessError):
        exiftool_sidecars.run_exiftool(command, retry_seconds=0)
    assert log.read_text() == "x"


def test_the_caller_hears_from_it_while_it_runs(tmp_path):
    command, _log = counting_command(tmp_path, "import time; time.sleep(0.5)")
    ticks = []
    exiftool_sidecars.run_exiftool(
        command, on_wait=lambda: ticks.append(1), poll_seconds=0.05)
    assert ticks
