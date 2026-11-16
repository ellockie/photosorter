"""The pipeline's vocabulary: its states and modes, its errors, and the small records
passed between a stage and the context.
"""

import threading
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

class PipelineState(str, Enum):
    PENDING = "pending"
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETE = "complete"
    FAILED = "failed"
    SKIPPED = "skipped"


class CollisionDecision(str, Enum):
    KEEP_EXISTING = "keep_existing"
    KEEP_CANDIDATE = "keep_candidate"
    RENAME_CANDIDATE = "rename_candidate"
    PROMPT = "prompt"
    DISCARD_DUPLICATE = "discard_duplicate"
    # Not a collision after all: two exposures inside one second (F9). Never
    # reached by NameCollisionResolver on its own -- pipeline_stages.siblings
    # settles the provable case before the resolver is asked, and a person
    # answering the collision prompt settles the case EXIF cannot prove.
    SIBLINGS = "siblings"
    # Two files, different bytes, and no evidence that either is the shot
    # (F4c). Neither keeps the uncontested name: both are renamed
    # <name>_DIFF_<own md5>_<n> and both stay where a representative goes, so
    # the folder shows a question rather than an answer plus an exception to
    # it. KEEP_CANDIDATE and RENAME_CANDIDATE survive only as answers a
    # *person* gives at the prompt, where naming a winner is a judgement
    # rather than a guess about file dates and sizes.
    MARK_BOTH = "mark_both"


class PipelineMode(str, Enum):
    CLI = "cli"
    UI = "ui"


class PipelineError(Exception):
    pass


class PipelinePaused(PipelineError):
    pass


class CatastrophicSafetyError(PipelineError):
    pass


class PipelineConfigError(PipelineError):
    pass


@dataclass(frozen=True)
class SafetySnapshotEntry:
    original_path: Path
    size: int
    modified_at: float
    md5: str


@dataclass
class PromptRequest:
    prompt_id: str
    prompt_type: str
    payload: dict
    stage_id: str | None = None
    answered: bool = False
    answer: dict | None = None
    # Set the moment an answer arrives, so a stage blocked in
    # PipelineContext.await_prompt() wakes immediately instead of polling.
    answered_event: threading.Event = field(
        default_factory=threading.Event, repr=False, compare=False)


@dataclass
class CollisionResult:
    decision: CollisionDecision
    original: Path | None = None
    duplicate: Path | None = None
    target_path: Path | None = None
    prompt: PromptRequest | None = None
    reason: str = ""
