r"""Write the hash manifests of an archive (ARCHIVE_STANDARD section 6.1, M1-M9).

    python tools/write_hash_manifests.py "d:\__PHOTOS_BACKUP\2024"            # report
    python tools/write_hash_manifests.py "d:\__PHOTOS_BACKUP\2024" --apply    # write

For every dated leaf folder under each target (a group carries none, M1) this
makes ``__HASHES\manifest.tsv`` hold the size, modification time and MD5 of
every file below it. Rows already in a manifest are trusted when the file's size
and whole-second mtime still match (M5), so a second run over an unchanged
archive reads no photograph and writes nothing.

Default is a report (T3): stat only, no file is read, nothing is written. It says
which folders have no manifest, which would change, and how many files would be
hashed. ``--apply`` hashes and writes, replacing a manifest through a temp file
(M6, the one stated exception to T2), and journals each folder it wrote.

The target is required: unlike the restructure tool this has no default archive,
so a mistyped command cannot start hashing a terabyte somewhere unintended.
Stdlib only; it runs on a bare interpreter, loading the leaf modules it needs
behind a stub ``src.pipeline_stages`` package.
"""

import argparse
import datetime
import importlib
import importlib.machinery
import importlib.util
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = REPO_ROOT / "config.json"
LOGS_FOLDER = "__LOGS"
JOURNAL_PREFIX = "_hash_manifests_journal_"


def load_engine():
    """The manifest engine, with ``src``'s package ``__init__`` files left unrun."""
    for name, folder in (
        ("src", REPO_ROOT / "src"),
        ("src.pipeline_stages", REPO_ROOT / "src" / "pipeline_stages"),
    ):
        if name in sys.modules:
            continue
        spec = importlib.machinery.ModuleSpec(name, None, is_package=True)
        module = importlib.util.module_from_spec(spec)
        module.__path__ = [str(folder)]
        sys.modules[name] = module
    return importlib.import_module("src.pipeline_stages.hash_manifest")


def load_taxonomy_overrides() -> dict:
    """Only the ``taxonomy`` block of config.json: a renamed folder is still excluded (S4)."""
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    taxonomy = data.get("taxonomy") if isinstance(data, dict) else None
    return {"taxonomy": taxonomy} if isinstance(taxonomy, dict) else {}


def journal_path(target: Path) -> Path:
    """J1: ``__LOGS`` directly under the run's target."""
    stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H.%M.%S")
    return target / LOGS_FOLDER / f"{JOURNAL_PREFIX}{stamp}.jsonl"


def append_journal(path: Path, event: str, **fields) -> None:
    record = {"at": datetime.datetime.now().isoformat(timespec="seconds"), "event": event}
    record.update(fields)
    path.parent.mkdir(exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def run_target(engine, target: Path, config: dict, apply: bool, quiet: bool) -> dict:
    totals = {"folders": 0, "new": 0, "changed": 0, "unchanged": 0, "files": 0,
              "to_hash": 0, "skipped": 0, "refused": 0, "failed": 0}
    refused: list = []
    journal = journal_path(target) if apply else None
    if journal:
        append_journal(journal, "start", target=str(target))

    for folder in engine.dated_leaf_folders(target, refused):
        totals["folders"] += 1
        try:
            plan = (engine.plan_and_hash if apply else engine.plan_folder)(folder, config, refused)
        except OSError as error:
            totals["failed"] += 1
            print(f"FAILED   {folder}: {error}")
            continue
        totals[plan.status] += 1
        totals["files"] += plan.files
        totals["to_hash"] += plan.to_hash
        totals["skipped"] += len(plan.skipped)
        for name, reason in plan.skipped:
            print(f"SKIPPED  {folder / name}: {reason}")
        if plan.status != "unchanged" and apply:
            try:
                engine.write_manifest(folder, config, plan.text)
            except OSError as error:
                totals["failed"] += 1
                print(f"FAILED   {folder}: {error}")
                continue
            append_journal(journal, "manifest", folder=str(folder), status=plan.status,
                           files=plan.files, hashed=plan.to_hash, reused=plan.reused,
                           dropped=plan.dropped)
        if not quiet and plan.status != "unchanged":
            verb = "wrote" if apply else "would write"
            print(f"{plan.status.upper():9}{folder}  ({verb}; {plan.files} files, "
                  f"{plan.to_hash} to hash, {plan.dropped} dropped)")

    totals["refused"] = len(refused)
    for path, reason in refused:
        print(f"REFUSED  {path}: {reason}")
    if journal:
        append_journal(journal, "end", **totals)
    return totals


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Write __HASHES/manifest.tsv for every dated leaf folder (M1-M9). "
                    "A report unless --apply is given.")
    parser.add_argument("targets", nargs="+", type=Path,
                        help="a root, year or month folder to cover (required)")
    parser.add_argument("--apply", action="store_true",
                        help="hash and write; without it nothing is read or written")
    parser.add_argument("--quiet", action="store_true", help="print only the summary")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    engine = load_engine()
    config = load_taxonomy_overrides()
    worst = 0
    for target in args.targets:
        if not target.is_dir():
            print(f"Not a folder: {target}")
            return 2
        totals = run_target(engine, target, config, args.apply, args.quiet)
        mode = "applied" if args.apply else "dry run, nothing written"
        print(f"{target}: {totals['folders']} dated folder(s) - {totals['new']} new, "
              f"{totals['changed']} changed, {totals['unchanged']} unchanged; "
              f"{totals['files']} file(s), {totals['to_hash']} "
              f"{'hashed' if args.apply else 'to hash'}; "
              f"{totals['skipped']} skipped, {totals['refused']} refused, "
              f"{totals['failed']} failed ({mode})")
        if totals["failed"]:
            worst = 1
    return worst


if __name__ == "__main__":
    sys.exit(main())
