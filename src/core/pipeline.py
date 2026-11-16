"""Stages and the orchestrator that runs them in order, timing each one.
"""

import shutil
import tempfile
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path

from src.utils.progress import format_duration
from src.utils.stage_banner import (
    announce_to_console, format_end, format_start,
)
from src.core.models import (
    PipelineError, PipelineMode, PipelinePaused, PipelineState,
)
from src.core.config import (
    normalize_suffix,
)
from src.core.fileops import (
    safe_delete,
)
from src.core.media import (
    MediaAsset,
)
from src.core.context import (
    PipelineContext,
)

@dataclass
class PipelineStage(ABC):
    stage_id: str
    display_name: str
    # One sentence saying what this stage does to the archive, in the terms a
    # person thinks in ("Moves every file out of inbox subfolders..."), not in
    # the terms the code thinks in. The dashboard shows it under the stage
    # name, so a reader never has to open the source to know what is running.
    # Where a stage is slow or destructive, say so here -- this is the only
    # place the UI has to explain a stage before it starts.
    description: str = ""
    dependencies: tuple[str, ...] = ()
    input_contract: tuple[str, ...] = ()
    output_contract: tuple[str, ...] = ()
    headless: bool = True

    @abstractmethod
    def execute(self, context: PipelineContext) -> PipelineContext:
        raise NotImplementedError

    def cleanup(self, context: PipelineContext) -> None:
        pass


class PipelineOrchestrator:
    def __init__(self, stages: list[PipelineStage], mode: PipelineMode = PipelineMode.CLI,
                 announce=None):
        self.stages = {
            stage.stage_id: stage
            for stage in stages
        }
        self.mode = mode
        # Where stage banners go. Injectable so tests can capture them; the
        # default writes to the console the run was launched from.
        self.announce = announce_to_console if announce is None else announce
        self._validate_graph()

    def _validate_graph(self) -> None:
        for stage in self.stages.values():
            for dependency in stage.dependencies:
                if dependency not in self.stages:
                    raise PipelineError(
                        f"Stage {stage.stage_id} depends on unknown stage {dependency}"
                    )

    def ordered_stages(self) -> list[PipelineStage]:
        pending = set(self.stages)
        complete = set()
        ordered = []

        while pending:
            ready = sorted(
                stage_id
                for stage_id in pending
                if all(dependency in complete for dependency in self.stages[stage_id].dependencies)
            )
            if not ready:
                raise PipelineError("Pipeline graph contains a cycle or unsatisfied dependency")
            for stage_id in ready:
                pending.remove(stage_id)
                complete.add(stage_id)
                ordered.append(self.stages[stage_id])

        return ordered

    def graph(self) -> dict:
        return {
            "nodes": [
                {
                    "id": stage.stage_id,
                    "label": stage.display_name,
                    # What the stage does, in words, so the dashboard can say
                    # it without the reader opening the source.
                    "description": stage.description,
                    "position": index,
                    "dependencies": list(stage.dependencies),
                    "headless": stage.headless,
                }
                for index, stage in enumerate(self.ordered_stages(), start=1)
            ],
            "total": len(self.stages),
        }

    def run(self, context: PipelineContext) -> PipelineContext:
        context.mode = self.mode
        ordered = self.ordered_stages()
        total = len(ordered)
        run_started = time.time()
        context.stage_timings["__run__"] = {
            "started_at": run_started,
            "stage_count": total,
        }
        try:
            for index, stage in enumerate(ordered, start=1):
                context = self._run_stage(context, stage, index, total)
        finally:
            # From a finally so an aborted run still gets its wall-clock and
            # its slowest-stage list -- which is exactly when you want them.
            self._close_run(context, run_started, total)
        return context

    def _close_run(self, context: PipelineContext, run_started: float, total: int) -> None:
        elapsed = time.time() - run_started
        finished = [
            (stage_id, timing.get("duration_seconds") or 0.0)
            for stage_id, timing in context.stage_timings.items()
            if stage_id != "__run__"
        ]
        ranked = sorted(finished, key=lambda item: item[1], reverse=True)
        context.stage_timings["__run__"] = {
            "started_at": run_started,
            "finished_at": time.time(),
            "duration_seconds": elapsed,
            "stage_count": total,
            "stages_run": len(finished),
            # Where the time actually went. Without this, "the run took 22
            # minutes" is a fact nobody can act on.
            "slowest": [
                {"stage_id": stage_id, "duration_seconds": seconds}
                for stage_id, seconds in ranked[:5]
            ],
        }
        if not finished:
            return
        context.log(
            f"Run finished in {format_duration(elapsed)} "
            f"({len(finished)}/{total} stages)"
        )
        for stage_id, seconds in ranked[:5]:
            if seconds < 1:
                continue
            share = (seconds / elapsed * 100) if elapsed else 0
            context.log(f"  time: {stage_id} {format_duration(seconds)} ({share:.0f}%)")

    def _run_stage(self, context: PipelineContext, stage: PipelineStage,
                   index: int, total: int) -> PipelineContext:
        """Run one stage between its two banners.

        The exit banner is emitted from a `finally`, so every path out of a
        stage — success, failure, pause, or an interrupt that no `except` here
        catches — is announced exactly once. A stage can never leave the
        transcript with an opening line and no closing one.

        Timing is recorded here rather than by the stages for the same reason
        the banners are: a stage cannot forget to do it, and a failing stage
        cannot skip it. The duration of a stage that died is the most useful
        one there is.
        """
        self.announce(format_start(index, total, stage.stage_id, stage.display_name))
        context.log(f"Stage: {stage.stage_id}")
        if stage.description:
            context.log(f"  {stage.description}")
        context.set_stage_state(stage.stage_id, PipelineState.ACTIVE)
        started = time.monotonic()
        context.stage_timings[stage.stage_id] = {
            "started_at": time.time(),
            "position": index,
            "outcome": None,
        }
        # Nothing below catches BaseException, so an interrupt lands here.
        outcome, detail = "ABORTED", ""
        try:
            if self.mode == PipelineMode.CLI and not stage.headless:
                raise PipelinePaused(f"Stage requires UI prompt: {stage.stage_id}")
            context = stage.execute(context)
            context.set_stage_state(stage.stage_id, PipelineState.COMPLETE)
            context.log("Completed.")
            outcome = "COMPLETE"
            return context
        except PipelinePaused as error:
            context.set_stage_state(stage.stage_id, PipelineState.PAUSED)
            context.log("Paused.")
            outcome, detail = "PAUSED", str(error)
            raise
        except Exception as error:
            context.set_stage_state(stage.stage_id, PipelineState.FAILED)
            context.log("Failed.")
            outcome, detail = "FAILED", repr(error)
            stage.cleanup(context)
            raise
        finally:
            duration = time.monotonic() - started
            context.stage_timings[stage.stage_id].update({
                "finished_at": time.time(),
                "duration_seconds": duration,
                "outcome": outcome,
                "detail": detail,
            })
            # A finished stage's progress bar is stale the moment it exits;
            # leaving it up makes a completed stage look mid-flight.
            context.set_stage_progress(stage.stage_id, None)
            self.announce(format_end(
                index, total, stage.stage_id, stage.display_name,
                outcome, duration, detail,
                stats=context.stage_stats.get(stage.stage_id),
            ))


@dataclass
class StagedWorkspaceStage(PipelineStage):
    target_extensions: tuple[str, ...] = ()
    sidecar_extension_map: dict[str, str] = field(default_factory=dict)

    def execute(self, context: PipelineContext) -> PipelineContext:
        temp_root = Path(context.config["paths"]["temp_root"])
        temp_root.mkdir(parents=True, exist_ok=True)
        workspace = Path(tempfile.mkdtemp(prefix=f"{self.stage_id}_", dir=temp_root))
        try:
            staged_assets = self.stage_assets(context, workspace)
            self.run_workspace(context, workspace, staged_assets)
            self.sweep_sidecars(staged_assets, workspace)
            return context
        finally:
            safe_delete(workspace)

    def stage_assets(self, context: PipelineContext, workspace: Path) -> list[MediaAsset]:
        workspace.mkdir(parents=True, exist_ok=True)
        wanted = {
            normalize_suffix(value)
            for value in self.target_extensions
        }
        staged_assets = []

        for asset in context.assets:
            if normalize_suffix(asset.primary_path.suffix) not in wanted:
                continue
            staged_path = workspace / asset.primary_path.name
            if asset.primary_path.exists():
                shutil.copy2(asset.primary_path, staged_path)
                staged_assets.append(MediaAsset(staged_path, dict(asset.sidecars), dict(asset.metadata), asset.asset_id))

        return staged_assets

    def run_workspace(self, context: PipelineContext, workspace: Path,
                      staged_assets: list[MediaAsset]) -> None:
        pass

    def sweep_sidecars(self, staged_assets: list[MediaAsset], workspace: Path) -> None:
        for staged_asset in staged_assets:
            for name, extension in self.sidecar_extension_map.items():
                candidate = workspace / (staged_asset.primary_path.stem + extension)
                if candidate.exists():
                    staged_asset.register_sidecar(name, candidate)
