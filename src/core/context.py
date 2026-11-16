"""``PipelineContext``: the one object a run's stages share -- config, state, prompts,
the safety snapshot, progress, and the event stream the dashboard reads.
"""

import os
import threading
import time
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass, field
from pathlib import Path

from src.utils.checksums import file_md5
from src.utils.progress import StageProgress
from src.core.models import (
    PipelineMode, PipelinePaused, PipelineState, PromptRequest, SafetySnapshotEntry,
)
from src.core.config import (
    PROMPT_POLL_SECONDS, default_config, is_protected, load_config, media_extensions,
    normalize_suffix, protected_intake_folders,
)
from src.core.fileops import (
    measure_folder,
)
from src.core.media import (
    MediaAsset,
)

@dataclass
class PipelineContext:
    assets: list[MediaAsset] = field(default_factory=list)
    config: dict = field(default_factory=default_config)
    counters: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    stage_states: dict[str, PipelineState] = field(default_factory=dict)
    stage_stats: dict[str, dict[str, int]] = field(default_factory=dict)
    # Three per-stage records, each with exactly one writer, so nothing has to
    # guess who owns a key:
    #   stage_stats     -- the stage: how much went in, out, and wrong.
    #   stage_timings   -- the orchestrator: when it ran and for how long.
    #   stage_progress  -- StageProgress: where a long stage is right now.
    stage_timings: dict[str, dict] = field(default_factory=dict)
    stage_progress: dict[str, dict] = field(default_factory=dict)
    # Free-form findings a stage wants a reader to see next to its node --
    # "3 files had no capture date", "42 GB rehashed". Distinct from the log,
    # which is a chronological transcript nobody scrolls back through.
    stage_notes: dict[str, list[str]] = field(default_factory=dict)
    input_snapshot: dict[str, SafetySnapshotEntry] = field(default_factory=dict)
    # File count and total bytes of each `__DONT_MOVE` folder, taken before
    # any stage runs. Not checksums: the pipeline is forbidden to read what is
    # in there, so its integrity is watched by size and count alone -- enough
    # to catch the pipeline having deleted or truncated something, for none of
    # the cost of hashing it.
    protected_snapshot: dict[str, dict] = field(default_factory=dict)
    safety_exceptions: dict[str, str] = field(default_factory=dict)
    prompt_queue: deque[PromptRequest] = field(default_factory=deque)
    prompt_answers: dict[str, dict] = field(default_factory=dict)
    # The prompt a stage is currently blocked on, so the dashboard can say so
    # instead of looking idle, and an abort request so it can let go.
    waiting_prompt_id: str | None = None
    abort_event: threading.Event = field(default_factory=threading.Event, repr=False)
    logs: list[str] = field(default_factory=list)
    mode: PipelineMode = PipelineMode.CLI
    run_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    provenance: dict[str, dict] = field(default_factory=dict)
    geodata: list[dict] = field(default_factory=list)
    # Event folders that folder-sorting moved assets into this run, and the
    # subset the screenshot-grouping stage actually opened in the grouper (as
    # their renamed __TO_SPLIT__ paths) — consumed by companion-reconciliation.
    affected_event_folders: set[Path] = field(default_factory=set)
    screenshot_grouped_folders: list[Path] = field(default_factory=list)
    lock: threading.RLock = field(default_factory=threading.RLock)

    @classmethod
    def from_config_file(cls, config_path: str | Path | None = None,
                         mode: PipelineMode = PipelineMode.CLI) -> "PipelineContext":
        return cls(config=load_config(config_path), mode=mode)

    def add_asset(self, asset: MediaAsset) -> None:
        with self.lock:
            self.assets.append(asset)

    def log(self, message: str) -> None:
        with self.lock:
            self.logs.append(message)

    def set_stage_state(self, stage_id: str, state: PipelineState) -> None:
        with self.lock:
            self.stage_states[stage_id] = state

    def set_stage_stats(self, stage_id: str, inputs: int | None = None,
                        outputs: int | None = None, errors: int | None = None,
                        **extra) -> None:
        """In / out / errors for a stage, plus any stage-specific numbers.

        ``extra`` is how a stage reports the counts only it knows about --
        ``skipped``, ``bytes``, ``folders`` -- without every such number having
        to become a parameter here. The dashboard renders them generically.
        """
        with self.lock:
            stats = self.stage_stats.setdefault(stage_id, {})
            if inputs is not None:
                stats["inputs"] = inputs
            if outputs is not None:
                stats["outputs"] = outputs
            if errors is not None:
                stats["errors"] = errors
            for key, value in extra.items():
                if value is not None:
                    stats[key] = value

    def set_stage_progress(self, stage_id: str, record: dict | None) -> None:
        """Where a long-running stage currently is. Written by StageProgress."""
        with self.lock:
            if record is None:
                self.stage_progress.pop(stage_id, None)
            else:
                self.stage_progress[stage_id] = record

    def add_stage_note(self, stage_id: str, note: str) -> None:
        """A finding worth showing next to the stage after it has finished."""
        with self.lock:
            notes = self.stage_notes.setdefault(stage_id, [])
            if note not in notes:
                notes.append(note)

    def progress(self, stage_id: str, activity: str, **kwargs) -> StageProgress:
        """A progress reporter bound to this context and stage."""
        return StageProgress(self, stage_id, activity, **kwargs)

    def media_extensions(self) -> set[str]:
        return media_extensions(self.config)

    def snapshot_inputs(self, roots: list[str | Path] | None = None,
                        stage_id: str | None = None) -> dict:
        """MD5 every media file about to be processed, so the run can prove
        later that none of them vanished.

        Reports progress: this reads every input byte, so on a big intake it is
        minutes of apparently doing nothing. ``stage_id`` is what binds the
        report to a dashboard node; without it the hashing is silent as before.

        Returns the tally the caller needs for its own log line.
        """
        roots = roots or [self.config["paths"]["unsorted_folder"]]
        media_extensions = self.media_extensions()
        chunk_size = self.config.get("safety", {}).get("hash_chunk_size", 1024 * 1024)
        snapshot = {}
        # `__DONT_MOVE` is not intake. The pipeline is forbidden to read it, it
        # never becomes an asset, and hashing it would both violate that and
        # let a file parked in there stand in for a genuinely lost input --
        # the two would collide on MD5 and the safety check would pass. It is
        # watched separately and much more cheaply; see `measure_folder`.
        protected = protected_intake_folders(self.config)

        # Walk first, hash second. Two passes over the tree costs one cheap
        # directory listing and buys a real total, so the progress bar is a
        # percentage from its first tick instead of an open-ended count.
        candidates: list[tuple[Path, os.stat_result]] = []
        # Where the intake actually came from, one entry per containing folder.
        # A count alone says how much arrived; this says from where, which is
        # what tells a stray import apart from the one you meant to run — and
        # these same folder names become origin labels in folder-intake.
        folders: dict[Path, dict] = {}
        protected_skipped = 0
        for root in roots:
            root_path = Path(root)
            if not root_path.exists():
                continue
            for path in root_path.rglob("*"):
                if not path.is_file() or normalize_suffix(path.suffix) not in media_extensions:
                    continue
                if is_protected(path, protected):
                    protected_skipped += 1
                    continue
                try:
                    stat = path.stat()
                except OSError:
                    continue
                candidates.append((path, stat))
                folder = folders.setdefault(
                    path.parent, {"files": 0, "bytes": 0, "root": root_path})
                folder["files"] += 1
                folder["bytes"] += stat.st_size

        total_bytes = sum(stat.st_size for _path, stat in candidates)
        reporter = None
        if stage_id:
            reporter = self.progress(
                stage_id,
                "Checksumming inputs",
                total=len(candidates),
                total_bytes=total_bytes,
            )

        duplicates = 0
        for path, stat in candidates:
            md5 = file_md5(path, chunk_size)
            if md5 in snapshot:
                # Two byte-identical inputs collapse to one snapshot entry, so
                # the "N files in" and "N hashes to find" numbers legitimately
                # differ. Counted rather than hidden: it is the difference
                # between a shrinking count and a lost file.
                duplicates += 1
            snapshot[md5] = SafetySnapshotEntry(
                original_path=path,
                size=stat.st_size,
                modified_at=stat.st_mtime,
                md5=md5,
            )
            if reporter:
                reporter.advance(size_bytes=stat.st_size)

        with self.lock:
            self.input_snapshot = snapshot

        tally = {
            "files": len(candidates),
            "bytes": total_bytes,
            "unique": len(snapshot),
            "duplicates": duplicates,
            "protected_skipped": protected_skipped,
            # Path order rather than count order: siblings stay together, so
            # the list reads as the tree it describes.
            "folders": [
                {
                    "path": path,
                    "root": info["root"],
                    "files": info["files"],
                    "bytes": info["bytes"],
                }
                for path, info in sorted(folders.items(), key=lambda item: str(item[0]).lower())
            ],
        }
        if reporter:
            reporter.finish()
        return tally

    def extend_snapshot(self, paths, stage_id: str | None = None) -> dict:
        """Bring media that arrived after the opening snapshot under the safety net.

        The opening snapshot is taken against the INBOX before any stage runs,
        so anything a later stage carries in — harvested from Camera Uploads,
        migrated from the legacy unsorted folder — was invisible to it, and a
        loss of those files went undetected. This is how such a stage says
        "these are mine now, watch them too".

        ``paths`` may name files or whole directories; a directory is walked,
        because the legacy migration moves entire folders in one go.

        Merges rather than replaces — `snapshot_inputs` overwrites the whole
        snapshot, so calling it a second time would discard the first.

        Files are hashed where they now sit, which means the single move that
        brought them here is not itself covered; every later move is, exactly
        as for files that started in the INBOX. Call this *after* the move has
        succeeded: registering a file that never actually arrived would have
        the safety check hunt at the end for something that was never taken.
        """
        media_extensions = self.media_extensions()
        chunk_size = self.config.get("safety", {}).get("hash_chunk_size", 1024 * 1024)
        protected = protected_intake_folders(self.config)

        candidates: list[tuple[Path, os.stat_result]] = []
        seen: set[Path] = set()
        for entry in paths:
            path = Path(entry)
            found = sorted(path.rglob("*")) if path.is_dir() else [path]
            for item in found:
                if not item.is_file() or normalize_suffix(item.suffix) not in media_extensions:
                    continue
                if is_protected(item, protected):
                    continue
                try:
                    resolved = item.resolve()
                    stat = item.stat()
                except OSError:
                    continue
                if resolved in seen:
                    continue
                seen.add(resolved)
                candidates.append((item, stat))

        if not candidates:
            return {"files": 0, "bytes": 0, "new_checksums": 0, "already_known": 0}

        total_bytes = sum(stat.st_size for _path, stat in candidates)
        reporter = None
        if stage_id:
            reporter = self.progress(
                stage_id,
                "Checksumming arrivals",
                total=len(candidates),
                total_bytes=total_bytes,
            )

        new_checksums, already_known = 0, 0
        for path, stat in candidates:
            md5 = file_md5(path, chunk_size)
            with self.lock:
                if md5 in self.input_snapshot:
                    already_known += 1
                else:
                    new_checksums += 1
                self.input_snapshot[md5] = SafetySnapshotEntry(
                    original_path=path,
                    size=stat.st_size,
                    modified_at=stat.st_mtime,
                    md5=md5,
                )
            if reporter:
                reporter.advance(size_bytes=stat.st_size)

        # Kept here rather than in each caller so the two numbers cannot drift
        # apart: every arrival is counted once, by the code that records it.
        self.counters["input_files_added_later"] += len(candidates)
        self.counters["input_bytes"] += total_bytes
        self.counters["input_checksums"] = len(self.input_snapshot)
        if reporter:
            reporter.finish()
        return {
            "files": len(candidates),
            "bytes": total_bytes,
            "new_checksums": new_checksums,
            "already_known": already_known,
        }

    def snapshot_protected_folders(self) -> dict[str, dict]:
        """Measure the `__DONT_MOVE` folders so a later pass can prove the
        pipeline left them alone. Stat only -- never their content."""
        measured = {
            str(folder): measure_folder(folder)
            for folder in protected_intake_folders(self.config)
        }
        with self.lock:
            self.protected_snapshot = measured
        return measured

    def verify_protected_folders(self) -> list[dict]:
        """Re-measure and return one entry per folder that changed.

        A change is reported, never repaired and never guessed at: the two
        explanations -- a pipeline bug, or the user editing their own staging
        folder mid-run -- look identical from here.
        """
        changed = []
        for folder_name, before in self.protected_snapshot.items():
            after = measure_folder(Path(folder_name))
            if after["files"] != before["files"] or after["bytes"] != before["bytes"]:
                changed.append({"folder": folder_name, "before": before, "after": after})
        return changed

    def register_safety_exception(self, md5: str, reason: str) -> None:
        with self.lock:
            self.safety_exceptions[md5] = reason

    def create_prompt(self, prompt_type: str, payload: dict, stage_id: str | None = None) -> PromptRequest:
        prompt = PromptRequest(
            prompt_id=uuid.uuid4().hex,
            prompt_type=prompt_type,
            payload=payload,
            stage_id=stage_id,
        )
        with self.lock:
            self.prompt_queue.append(prompt)
        return prompt

    def answer_prompt(self, prompt_id: str, answer: dict) -> None:
        with self.lock:
            self.prompt_answers[prompt_id] = answer
            for prompt in self.prompt_queue:
                if prompt.prompt_id == prompt_id:
                    prompt.answered = True
                    prompt.answer = answer
                    prompt.answered_event.set()
                    break

    def await_prompt(self, prompt: PromptRequest, auto_answer: dict | None = None,
                     dismiss_after: float | None = None) -> dict:
        """Block until the user answers `prompt`. There is no timeout.

        A prompt exists because the pipeline cannot proceed without a human
        decision — resolving a name collision, converting RAWs by hand, naming
        the folders the grouper just created. Guessing after N seconds is
        always wrong: it either discards the user's work or writes a decision
        they never made. So this waits as long as it takes, and the only ways
        out are an answer or an explicit abort (the dashboard's Pause button,
        via `request_abort`).

        Waking is event-driven; the short poll interval exists only so an abort
        raised on another thread is noticed promptly.

        Outside UI mode nobody can answer. Rather than hang a headless run
        forever, `auto_answer` supplies the documented fallback and the choice
        is logged; without one, the run pauses as it always has.

        `dismiss_after` is the one exception to "no timeout", for a prompt
        that only reports findings (the log carries them) and whose
        `auto_answer` is the harmless "carry on": after that many seconds the
        window is answered for you, and the log says so. It needs `auto_answer`.
        """
        if prompt.answered:
            return prompt.answer or {}

        if self.mode != PipelineMode.UI:
            if auto_answer is None:
                raise PipelinePaused(
                    f"Prompt {prompt.prompt_type} needs the dashboard to answer it"
                )
            self.log(
                f"No UI to answer {prompt.prompt_type}, continuing with {auto_answer}"
            )
            self.answer_prompt(prompt.prompt_id, auto_answer)
            return auto_answer

        with self.lock:
            self.waiting_prompt_id = prompt.prompt_id
        self.log(f"Waiting for you: {prompt.prompt_type} (the pipeline will not time out)")
        deadline = (
            time.monotonic() + dismiss_after
            if dismiss_after and auto_answer is not None else None
        )
        try:
            while not prompt.answered_event.wait(PROMPT_POLL_SECONDS):
                if self.abort_event.is_set():
                    raise PipelinePaused(
                        f"Run aborted while waiting for {prompt.prompt_type}"
                    )
                if deadline is not None and time.monotonic() >= deadline:
                    self.log(
                        f"{prompt.prompt_type} dismissed after {dismiss_after:g}s, "
                        f"continuing with {auto_answer}"
                    )
                    self.answer_prompt(prompt.prompt_id, auto_answer)
                    break
        finally:
            with self.lock:
                self.waiting_prompt_id = None
        self.log(f"Answered {prompt.prompt_type}: {prompt.answer}")
        return prompt.answer or {}

    def request_abort(self) -> None:
        """Release any stage blocked in `await_prompt`, ending the run."""
        self.abort_event.set()

    def clear_abort(self) -> None:
        self.abort_event.clear()
