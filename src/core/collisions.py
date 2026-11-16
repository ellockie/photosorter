"""``NameCollisionResolver``: what happens when a file's target name is taken
(F4: duplicate, differing, lower resolution).
"""

from pathlib import Path

from src.utils.checksums import file_md5
from src.utils.dimensions import is_downscaled
from src.core.models import (
    CollisionDecision, CollisionResult,
)
from src.core.config import (
    DEFAULT_COLLISION_THRESHOLD,
)
from src.core.context import (
    PipelineContext,
)

class NameCollisionResolver:
    """Which of two files claiming one name keeps it, and what the other is called.

    The three F4 suffixes are not interchangeable and this class is where the
    difference is decided. ``_DUPE`` is a claim of **byte-identity** — the loser
    adds nothing, and the checksum in its name is the proof. A file whose bytes
    differ is never a duplicate however alike the two look, so it takes
    ``_DIFF`` (a question for a person) or ``_LOWRES`` (a smaller rendering
    of the same shot).

    Naming a byte-different loser ``_DUPE`` was PS-10: two exposures a second
    apart were filed as copies of each other, and the hash on one of them said
    nothing about the other. Whether such a pair is two exposures at all is not
    decided here — ``pipeline_stages.siblings`` answers that (F9), before a
    collision that turns out to be no collision ever reaches this class.

    **A byte-different pair has no loser** (F4c). The file dates and sizes
    this class used to rank such a pair by say nothing about which of two
    images somebody wanted, so the answer is ``MARK_BOTH``: both files
    marked, neither holding the uncontested name. The only ranking left is
    the one a person makes at the prompt.
    """

    def __init__(self, threshold: float = DEFAULT_COLLISION_THRESHOLD,
                 duplicate_suffix: str = "_DUPE",
                 low_res_suffix: str = "_LOWRES",
                 differing_suffix: str = "_DIFF"):
        self.threshold = threshold
        self.duplicate_suffix = duplicate_suffix
        self.low_res_suffix = low_res_suffix
        self.differing_suffix = differing_suffix

    @classmethod
    def from_context(cls, context: PipelineContext) -> "NameCollisionResolver":
        collision = context.config.get("collision", {})
        return cls(
            threshold=collision.get("significantly_smaller_ratio", DEFAULT_COLLISION_THRESHOLD),
            duplicate_suffix=collision.get("duplicate_suffix", "_DUPE"),
            low_res_suffix=collision.get("low_res_suffix", "_LOWRES"),
            differing_suffix=collision.get("differing_suffix", "_DIFF"),
        )

    def resolve(self, existing: str | Path, candidate: str | Path,
                context: PipelineContext | None = None, stage_id: str | None = None,
                existing_dimensions: tuple[int, int] | None = None,
                candidate_dimensions: tuple[int, int] | None = None) -> CollisionResult:
        existing = Path(existing)
        candidate = Path(candidate)
        existing_md5 = file_md5(existing) if existing.exists() else None
        candidate_md5 = file_md5(candidate) if candidate.exists() else None

        if existing_md5 and existing_md5 == candidate_md5:
            if context:
                context.register_safety_exception(candidate_md5, "Exact duplicate collision")
            return CollisionResult(
                decision=CollisionDecision.DISCARD_DUPLICATE,
                original=existing,
                duplicate=candidate,
                reason="identical-md5",
            )

        existing_stat = existing.stat()
        candidate_stat = candidate.stat()

        # "_LOWRES" is a claim about **resolution**, and only the pixel count
        # can support it. The byte ratio is kept as a first filter -- a
        # downscale is always much lighter -- but it decides nothing on its
        # own: two exposures of one scene can differ by more than half on
        # compressibility alone at identical dimensions, which is exactly how a
        # 4000x3000 photograph came to be filed as a low-resolution copy of a
        # different 4000x3000 photograph (PS-10). Equal or unknown dimensions
        # are never a downscale, so such a pair falls through to the rules
        # below and ends up a question rather than a false answer.
        smaller, larger = (
            (existing, candidate)
            if existing_stat.st_size < candidate_stat.st_size
            else (candidate, existing)
        )
        smaller_dimensions, larger_dimensions = (
            (existing_dimensions, candidate_dimensions)
            if smaller == existing
            else (candidate_dimensions, existing_dimensions)
        )
        smaller_size = min(existing_stat.st_size, candidate_stat.st_size)
        larger_size = max(existing_stat.st_size, candidate_stat.st_size)
        if (larger_size and smaller_size / larger_size < self.threshold
                and is_downscaled(larger_dimensions, smaller_dimensions)):
            # The **smaller** file is the one that carries _LOWRES, whichever
            # side of the collision it arrived on. Returning RENAME_CANDIDATE
            # unconditionally put the suffix on the incoming file even when the
            # incoming file was the full-resolution one, so the archive ended
            # up with a 7.4 MB original labelled a low-resolution copy of a
            # 2.0 MB file.
            return CollisionResult(
                decision=(CollisionDecision.RENAME_CANDIDATE if smaller == candidate
                          else CollisionDecision.KEEP_CANDIDATE),
                original=larger,
                duplicate=smaller,
                target_path=self._duplicate_path(smaller, self.low_res_suffix),
                reason="significantly-smaller",
            )

        # Past the identical-MD5 branch above, the two files provably differ,
        # and F9 has already ruled out the one case where that is not a defect.
        # So this is F4's question -- and it is a question about *both* files.
        #
        # These two orderings used to answer it: the older, larger file kept
        # the name and the other became a ``_DIFFERS``. The ranking was
        # invented. A modification time is when a copy was written, not when a
        # shutter opened, and a smaller file is a differently compressed one,
        # not a worse one -- neither says which image a person meant to keep.
        # Ranking on them put one of two unexamined images at the top level
        # wearing the archive's canonical name for that shot, which is an
        # answer the archive cannot support (V4).
        #
        # The orderings are kept as the test for "is this decidable without a
        # person?", because that is all they were ever evidence of -- but what
        # they now decide is that the pair is settled automatically rather than
        # which member wins. ``MARK_BOTH`` says the true thing: two files claim
        # this name, here is the checksum of each, and a person chooses. They
        # stay side by side where a representative goes; ``__DUPLICATES`` is
        # for a file proved to be a byte-identical copy of another, and nothing
        # here is proved.
        if (existing_stat.st_mtime <= candidate_stat.st_mtime
                and existing_stat.st_size >= candidate_stat.st_size) or (
                candidate_stat.st_mtime <= existing_stat.st_mtime
                and candidate_stat.st_size >= existing_stat.st_size):
            return CollisionResult(
                decision=CollisionDecision.MARK_BOTH,
                original=existing,
                duplicate=candidate,
                reason="different-bytes",
            )

        prompt = None
        if context:
            prompt = context.create_prompt(
                "name_collision",
                {
                    "existing": self._path_payload(existing),
                    "candidate": self._path_payload(candidate),
                },
                stage_id=stage_id,
            )

        return CollisionResult(
            decision=CollisionDecision.PROMPT,
            prompt=prompt,
            reason="ambiguous",
        )

    def _duplicate_path(self, path: Path, suffix: str) -> Path:
        return path.with_name(f"{path.stem}{suffix}{path.suffix}")

    def _path_payload(self, path: Path) -> dict:
        stat = path.stat()
        return {
            "path": str(path),
            "size": stat.st_size,
            "modified_at": stat.st_mtime,
            "md5": file_md5(path),
        }
