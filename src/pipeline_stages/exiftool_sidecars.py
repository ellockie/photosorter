"""Dependency-free ExifTool helpers for writing ``._exif`` sidecars.

The live ingest stages and ``tools/restructure_archive.py`` both need the same
command-line and Windows command-length rules. Keeping those here lets the
maintenance tool load them without importing ``src.core`` or the pipeline.
"""

import subprocess
import time
from dataclasses import dataclass
from pathlib import Path


MAX_COMMAND_CHARS = 24000
SIDECAR_SUFFIX = "._exif"
WRITE_FORMAT = "%d%f.%e" + SIDECAR_SUFFIX

# The ExifTool this project runs, decided in one place (T8) because five
# callers were each spelling the fallback ``"exiftool"`` and so each depending
# on whatever the OS search order happened to hand them.
#
# **Which binary answers to the bare name is not a detail.** Windows searches
# the working directory before PATH, so a run started from the repo root got
# the bundled copy and a run started anywhere else got whatever is on PATH --
# on this machine a 2015 build that cannot open a path longer than 260
# characters. That build does not fail loudly: it reports "File not found" for
# a file that is plainly there, so the sidecar is simply never written, and a
# shot with no sidecar has no ``SubSecTimeOriginal`` for F9 to read. Siblings
# would quietly stop being detected in exactly the deep folders -- long group
# and event names -- where bursts are most likely to sit.
#
# So the bundled binary is preferred over the bare name, and an explicit path
# in config still wins over both: a person naming a specific ExifTool means it.
BUNDLED_EXIFTOOL = "exiftool.exe"
DEFAULT_EXIFTOOL = "exiftool"


def bundled_exiftool(project_root: str | Path) -> Path:
    """Where this repo keeps its own ExifTool.

    It is the small launcher, not the standalone build, so it reads its Perl
    from the ``exiftool_files`` folder beside it -- the pair travels together
    or neither works.
    """
    return Path(project_root) / BUNDLED_EXIFTOOL


def exiftool_command(config: dict, project_root: str | Path) -> str:
    """The ExifTool to invoke: an explicit one from config, else the bundled one.

    Falls back to the bare name only when the repo has no bundled copy, which
    keeps the helpers usable outside a checkout.
    """
    configured = (config.get("external_tools") or {}).get("exiftool")
    if configured and configured != DEFAULT_EXIFTOOL:
        return configured           # a person named one; that is the answer
    bundled = bundled_exiftool(project_root)
    return str(bundled) if bundled.is_file() else DEFAULT_EXIFTOOL


# The Windows priority every ExifTool of ours runs at.
#
# A child of a Below Normal process inherits Below Normal, and a whole console
# session can be put there by a process manager (Process Lasso's ProBalance
# lowered Windows Terminal, and with it everything started from it). On an idle
# machine that is invisible. With another program filling every core at Normal
# -- explorer.exe did, 2026-12-26 -- ExifTool got almost no CPU at all: one
# sidecar a minute, a stage that looked hung. One step *above* Normal, because
# ProBalance only lowers Normal processes, and a single ExifTool is
# single-threaded, so it can never take more than one core.
EXIFTOOL_PRIORITY = getattr(subprocess, "ABOVE_NORMAL_PRIORITY_CLASS", 0)

# ExifTool itself exits 0 or 1 (1: some files could not be read). Anything else
# means its Perl never started -- typically "Can't locate warnings.pm:
# Permission denied", when Dropbox or the antivirus holds one of the library
# files for a moment. Nothing was written, so trying again is safe and works.
EXIFTOOL_EXIT_CODES = (0, 1)
START_ATTEMPTS = 3
START_RETRY_SECONDS = 2.0
POLL_SECONDS = 1.0


def run_exiftool(command: list[str], on_wait=None,
                 poll_seconds: float = POLL_SECONDS,
                 retry_seconds: float = START_RETRY_SECONDS) -> None:
    """Run one sidecar-writing ExifTool command to its end.

    Raises what ``subprocess.check_call`` raises. ``on_wait`` is called about
    once every ``poll_seconds`` while ExifTool works, so a caller can count the
    sidecars written so far: ExifTool itself says nothing until it is done.
    """
    for attempt in range(1, START_ATTEMPTS + 1):
        with subprocess.Popen(command, creationflags=EXIFTOOL_PRIORITY) as process:
            try:
                while True:
                    try:
                        code = process.wait(timeout=poll_seconds)
                        break
                    except subprocess.TimeoutExpired:
                        if on_wait is not None:
                            on_wait()
            except BaseException:
                process.kill()
                raise
        if code in EXIFTOOL_EXIT_CODES or attempt == START_ATTEMPTS:
            break
        time.sleep(retry_seconds)
    if code:
        raise subprocess.CalledProcessError(code, command)


def _read_output(command: list[str]) -> bytes:
    return subprocess.check_output(command, creationflags=EXIFTOOL_PRIORITY)


def chunk_targets(targets: list[Path],
                  budget: int = MAX_COMMAND_CHARS) -> list[list[str]]:
    """Split targets below Windows' approximately 32K command-line limit."""
    chunks: list[list[str]] = []
    current: list[str] = []
    used = 0
    for target in targets:
        argument = str(target)
        cost = len(argument) + 3
        if current and used + cost > budget:
            chunks.append(current)
            current = []
            used = 0
        current.append(argument)
        used += cost
    if current:
        chunks.append(current)
    return chunks


def adjacent_sidecar(media: str | Path) -> Path:
    """The canonical X1 sidecar name next to ``media``."""
    media = Path(media)
    return media.with_name(media.name + SIDECAR_SUFFIX)


def read_metadata_text(target, exiftool="exiftool", runner=None) -> str:
    """Read one file's ExifTool report without creating or changing a file."""
    runner = _read_output if runner is None else runner
    output = runner([str(exiftool), "-a", "-u", "-g1", str(target)])
    if isinstance(output, bytes):
        return output.decode("iso-8859-1")
    return str(output)


def media_exif_text(media, exiftool="exiftool", runner=None) -> str | None:
    """One file's own ExifTool report, or None when it could not be read.

    The distinction is the whole point of the return type. "Read it, and it
    records no sub-second" and "could not read it at all" are different
    answers: the first is F9a's "nothing to compare" and is final, the second
    means the question has not been asked yet and a caller may still fall back
    to whatever it has cached.

    Broad on purpose about what counts as unreadable -- a missing ExifTool, an
    unsupported file, a non-zero exit -- because none of those is an error a
    name collision should die on.
    """
    try:
        return read_metadata_text(media, exiftool, runner)
    except Exception:
        return None


@dataclass
class GenerationReport:
    """Sidecars produced by ExifTool and media it could not process."""

    requested: int = 0
    created: list = None
    missing: list = None
    errors: int = 0

    def __post_init__(self):
        self.created = [] if self.created is None else self.created
        self.missing = [] if self.missing is None else self.missing


def generate_adjacent_sidecars(targets, exiftool="exiftool",
                               log=lambda _message: None,
                               runner=None) -> GenerationReport:
    """Extract metadata beside each target without overwriting any file.

    ExifTool first writes ``<full media name>._exif`` beside the RAW. The
    restructure caller then moves it into ``__RAW/__EXIF`` (X1/X10). ``-w`` is
    deliberately used without ``!``: an unexpected existing path is reported,
    never replaced (T2).
    """
    targets = [Path(target) for target in targets]
    report = GenerationReport(requested=len(targets))
    runner = run_exiftool if runner is None else runner
    command = [str(exiftool), "-a", "-u", "-g1", "-w", WRITE_FORMAT]

    for chunk in chunk_targets(targets):
        try:
            runner(command + chunk)
        except FileNotFoundError as error:
            if getattr(error, "winerror", None) == 206:
                log(f"ExifTool command line was too long: {error}")
            else:
                log(f"ExifTool executable not found: {exiftool}")
            report.errors += 1
        except subprocess.CalledProcessError as error:
            # ExifTool may still have written the readable files in this chunk.
            log(f"ExifTool reported errors (exit code {error.returncode})")
            report.errors += 1
        except OSError as error:
            log(f"ExifTool sidecar generation failed: {error}")
            report.errors += 1

        for name in chunk:
            media = Path(name)
            sidecar = adjacent_sidecar(media)
            if sidecar.is_file():
                report.created.append(sidecar)
            else:
                report.missing.append(media)

    return report
