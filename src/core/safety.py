"""The safety validation stage: a checksummed snapshot of what goes in, and proof
that every input is accounted for coming out (T1).
"""

from pathlib import Path

from src.utils.checksums import file_md5
from src.utils.progress import format_bytes, format_count
from src.core.models import (
    CatastrophicSafetyError,
)
from src.core.config import (
    dont_move_folder_name, is_protected, media_extensions, normalize_suffix,
    protected_intake_folders,
)
from src.core.context import (
    PipelineContext,
)
from src.core.pipeline import (
    PipelineStage,
)

class SafetyValidationStage(PipelineStage):
    """Proves no input file was lost, by finding every input MD5 in the output.

    This is the stage that takes the longest, and the reason is worth stating
    plainly because it is not obvious from the outside: there is no index of
    the archive's checksums, so the only way to prove a file is still there is
    to read it. It therefore walks *the whole archive root* -- not just this
    run's output -- and MD5s every media file in it. On a multi-terabyte
    archive that is minutes to hours of pure disk read, every run, and it
    scales with the size of the archive rather than the size of the intake.

    So it says so: how many files and bytes it is about to read, then a live
    count with a throughput and an ETA, then what it proved.
    """

    def __init__(self):
        super().__init__(
            stage_id="safety-validation",
            display_name="Safety Validation",
            description=(
                "Proves nothing was lost: re-reads and checksums every media "
                "file in the archive and confirms each input file's MD5 is "
                "among them. Slowest stage by far -- its cost is the size of "
                "the whole archive, not of this run's intake."
            ),
        )

    def execute(self, context: PipelineContext) -> PipelineContext:
        if not context.config.get("safety", {}).get("enabled", True):
            context.log("Safety validation disabled in config, skipping")
            context.add_stage_note(self.stage_id, "disabled in config")
            return context

        expected = {
            md5: entry
            for md5, entry in context.input_snapshot.items()
            if md5 not in context.safety_exceptions
        }
        output_roots = self._output_roots(context)
        chunk_size = context.config.get("safety", {}).get("hash_chunk_size", 1024 * 1024)

        if expected:
            context.log(
                f"Verifying {format_count(len(expected))} ingested file(s) survived the run."
            )
            context.log(
                "  Every media file under the output roots has to be re-read and "
                "checksummed -- there is no stored index to consult, so this stage "
                "costs the size of the archive, not the size of the intake:"
            )
        else:
            context.log(
                "Nothing was ingested this run, so no checksums have to be matched; "
                "the output roots are still walked for zero-byte files."
            )

        candidates, zero_byte_files, per_root = self._scan(context, output_roots)
        for root, count, size in per_root:
            context.log(f"  - {root}: {format_count(count)} files, {format_bytes(size)}")

        total_bytes = sum(size for _path, size in candidates)

        if expected:
            context.log(
                f"  Reading {format_count(len(candidates))} files "
                f"({format_bytes(total_bytes)}) to match {format_count(len(expected))} checksum(s)."
            )
            found = self._hash_all(context, candidates, chunk_size, expected, total_bytes)
        else:
            # Hashing exists only to locate this run's inputs. With none to
            # locate, reading every byte of the archive proves nothing, so the
            # walk alone is the whole stage.
            found = set()
            total_bytes = 0
            context.log(
                f"  Skipped checksumming {format_count(len(candidates))} archive "
                "file(s): with no inputs to account for, there is nothing to match."
            )
            context.add_stage_note(self.stage_id, "no intake this run, checksumming skipped")

        missing = [
            entry.original_path
            for md5, entry in expected.items()
            if md5 not in found
        ]
        matched = len(expected) - len(missing)
        context.set_stage_stats(
            self.stage_id,
            inputs=len(expected),
            outputs=matched,
            errors=len(missing) + len(zero_byte_files),
            scanned=len(candidates),
            bytes_read=total_bytes,
        )
        context.counters["safety_files_scanned"] = len(candidates)
        context.counters["safety_bytes_read"] = total_bytes
        context.counters["safety_inputs_matched"] = matched

        # Before the raise, not after: a run that is already failing is
        # exactly when it matters whether the protected folder was disturbed
        # too, and a raise here would take that answer with it.
        self._verify_protected(context)

        if zero_byte_files or missing:
            # Log the specific offenders so the dashboard shows what actually
            # failed, not just a count. Cap the lists to avoid flooding the UI.
            for path in missing[:50]:
                context.log(f"  ! missing from output: {path}")
            for path in zero_byte_files[:50]:
                context.log(f"  ! zero-byte output: {path}")
            truncated = " (list truncated, see logs)" if len(missing) > 50 or len(zero_byte_files) > 50 else ""
            raise CatastrophicSafetyError(
                "Safety validation failed: "
                f"{len(missing)} input file(s) not found in output by MD5, "
                f"{len(zero_byte_files)} zero-byte output file(s).{truncated}"
            )

        if expected:
            context.add_stage_note(
                self.stage_id,
                f"all {format_count(matched)} ingested file(s) accounted for in "
                f"{format_count(len(candidates))} archive files ({format_bytes(total_bytes)} read)",
            )
            context.log(
                f"All {format_count(matched)} ingested file(s) accounted for; "
                "no zero-byte outputs."
            )
        else:
            context.log(
                f"Walked {format_count(len(candidates))} archive file(s); no zero-byte outputs."
            )
        return context

    def _verify_protected(self, context: PipelineContext) -> None:
        """Confirm the pipeline left the `__DONT_MOVE` folders exactly as it
        found them.

        Reported, not raised. The pipeline never touches these folders, so a
        change is far more likely to be the user editing their own staging
        area while a long run was going than a pipeline bug -- and ending a
        twenty-minute run over files the pipeline was not handling would be
        the wrong trade. It is loud in the log and on the stage's node, and
        the counter is there for anything that wants to escalate it.
        """
        if not context.protected_snapshot:
            return
        changed = context.verify_protected_folders()
        if not changed:
            watched = sum(
                entry["files"] for entry in context.protected_snapshot.values()
            )
            if watched:
                context.log(
                    f"{format_count(watched)} file(s) in "
                    f"{dont_move_folder_name(context.config)} are as they were, untouched."
                )
            return

        context.counters["protected_folders_changed"] = len(changed)
        for entry in changed:
            before, after = entry["before"], entry["after"]
            context.log(
                f"  ! {entry['folder']} CHANGED during the run: "
                f"{format_count(before['files'])} -> {format_count(after['files'])} file(s), "
                f"{format_bytes(before['bytes'])} -> {format_bytes(after['bytes'])}"
            )
        lost = sum(
            max(0, entry["before"]["files"] - entry["after"]["files"])
            for entry in changed
        )
        note = (
            f"{dont_move_folder_name(context.config)} changed during the run"
            + (f" -- {format_count(lost)} file(s) fewer than at the start"
               if lost else " (nothing lost; files were added or grew)")
        )
        context.log(f"  ! {note}. The pipeline is not supposed to touch it.")
        context.add_stage_note(self.stage_id, note)

    def _scan(self, context: PipelineContext, output_roots: list[Path]):
        """List what has to be hashed, per root, before hashing any of it.

        The walk is cheap next to the hashing and it is what turns the bar into
        a percentage. The per-root breakdown is the answer to "why is this
        slow" -- it names the root holding the millions of files.
        """
        media_extensions = context.media_extensions()
        walk = context.progress(self.stage_id, "Scanning output roots", unit="files")
        candidates: list[tuple[Path, int]] = []
        zero_byte_files: list[Path] = []
        per_root = []
        # Excluded on both sides or on neither. Scanning `__DONT_MOVE` for
        # output would let a file parked there satisfy a lost input's checksum
        # -- a false pass, which is worse than the false failure it looks like
        # it is avoiding -- and would fail the run over a zero-byte file the
        # user deliberately keeps there. Its integrity is checked separately.
        protected = protected_intake_folders(context.config)
        # The output roots nest: READY and INBOX live *inside* root_folder in
        # the default layout, so walking all three visits those files two or
        # three times. Hashing them twice reads the same bytes twice and
        # proves nothing new, so each resolved path counts once, for the first
        # root that reaches it.
        seen: set[Path] = set()

        for root in output_roots:
            if not root.exists():
                context.log(f"  - {root}: does not exist, skipped")
                continue
            walk.set_activity("Scanning output roots", note=str(root))
            root_count, root_bytes = 0, 0
            for path in root.rglob("*"):
                if not path.is_file() or normalize_suffix(path.suffix) not in media_extensions:
                    continue
                if is_protected(path, protected):
                    continue
                try:
                    resolved = path.resolve()
                    size = path.stat().st_size
                except OSError:
                    continue
                if resolved in seen:
                    continue
                seen.add(resolved)
                if size == 0:
                    zero_byte_files.append(path)
                    continue
                candidates.append((path, size))
                root_count += 1
                root_bytes += size
                walk.advance()
            per_root.append((root, root_count, root_bytes))
        walk.finish()
        return candidates, zero_byte_files, per_root

    def _hash_all(self, context: PipelineContext, candidates, chunk_size: int,
                  expected: dict, total_bytes: int) -> set[str]:
        """Checksum everything, reporting throughput and what is still owed.

        The note carries the count still unaccounted for, so a run watching
        this stage can see the number fall to zero rather than only learning
        the verdict at the end.
        """
        reporter = context.progress(
            self.stage_id,
            "Checksumming archive",
            total=len(candidates),
            total_bytes=total_bytes,
        )
        found: set[str] = set()
        outstanding = len(expected)
        for path, size in candidates:
            md5 = file_md5(path, chunk_size)
            if md5 in expected and md5 not in found:
                outstanding -= 1
            found.add(md5)
            reporter.advance(
                size_bytes=size,
                note=f"{format_count(outstanding)} of this run's files still to find",
            )
        context.log(reporter.finish())
        return found

    def _output_roots(self, context: PipelineContext) -> list[Path]:
        paths = context.config.get("paths", {})
        configured = paths.get("output_roots")
        if configured:
            return [Path(path) for path in configured]
        return [
            Path(paths.get("root_folder", "")),
            Path(paths.get("ready_folder", "")),
            Path(paths.get("unsorted_folder", "")),
        ]
