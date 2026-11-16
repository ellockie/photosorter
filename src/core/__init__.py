"""The pipeline core: configuration, file primitives, context, stages, safety, collisions.

This package replaced a single ``src/core.py``. Every name it defined is still
importable from ``src.core``, which is all the rest of the project does; the parts
import each other in one direction only --

    models -> config -> fileops -> media -> context -> pipeline -> safety, collisions

so a part never needs the ones after it. Patch a name on the part that owns it, not
here: ``src.core.safe_move`` is a copy of ``src.core.fileops.safe_move``.
"""

from src.utils.checksums import file_md5  # noqa: F401  (re-export)

from src.core.models import (
    CatastrophicSafetyError, CollisionDecision, CollisionResult, PipelineConfigError,
    PipelineError, PipelineMode, PipelinePaused, PipelineState, PromptRequest,
    SafetySnapshotEntry,
)  # noqa: F401

from src.core.config import (
    CONFIG_FILE_NAME, DEFAULT_COLLISION_THRESHOLD, DEFAULT_DASHBOARD_PORT,
    DEFAULT_RETRY_ATTEMPTS, DEFAULT_RETRY_DELAY_SECONDS, PHOTO_ROOTS_KEY, PROMPT_POLL_SECONDS,
    TIMEZONE_FILE_NAME, _confine_ingest_paths, _load_timezone_file, _warn_timezone_config,
    declared_root_folder, default_config, dont_move_folder_name, is_protected, load_config,
    media_extensions, merge_dicts, normalize_config_paths, normalize_suffix, photo_roots,
    project_root, protected_intake_folders, relativize_config_paths, save_config,
    timezone_file_path,
)  # noqa: F401

from src.core.fileops import (
    measure_folder, safe_delete, safe_move, safe_rename, same_file, with_retry,
)  # noqa: F401

from src.core.media import (
    MediaAsset,
)  # noqa: F401

from src.core.context import (
    PipelineContext,
)  # noqa: F401

from src.core.pipeline import (
    PipelineOrchestrator, PipelineStage, StagedWorkspaceStage,
)  # noqa: F401

from src.core.safety import (
    SafetyValidationStage,
)  # noqa: F401

from src.core.collisions import (
    NameCollisionResolver,
)  # noqa: F401
