"""Hash manifests: ARCHIVE_STANDARD 6.1 (M1-M9), on a scratch tree.

Every test builds its own tree under ``tmp_path``; nothing here touches an archive.
"""

import hashlib
import importlib.util
import os
import sys
from pathlib import Path

from src.pipeline_stages import hash_manifest as hm
from src.pipeline_stages.taxonomy import DEFAULT_TAXONOMY

TOOL_PATH = Path(__file__).resolve().parent.parent / "tools" / "write_hash_manifests.py"
DAY = "2024-03-09_(Sat)"


def _load_tool():
    spec = importlib.util.spec_from_file_location("write_hash_manifests", TOOL_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tool = _load_tool()


def md5(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()


def put(path: Path, data: bytes = b"x", mtime: int | None = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    if mtime is not None:
        os.utime(path, ns=(mtime, mtime))
    return path


def event(tmp_path: Path, name: str = f"{DAY} Trip") -> Path:
    return tmp_path / "2024" / "03. March" / name


def leaves(root: Path) -> list[Path]:
    return list(hm.dated_leaf_folders(root, []))


# -- M1: which folders ---------------------------------------------------------

def test_a_dated_leaf_is_found_and_a_group_is_not(tmp_path):
    group = tmp_path / "2024" / "03. March" / "2024-03-01_(Fri)___GROUP___[ Polska ]"
    child = group / "2024-03-02_(Sat) Krakow"
    put(child / "a.jpg")
    put(group / "__GEOLOCATIONS" / "track.gpx")
    assert leaves(tmp_path) == [child]


def test_tool_folders_are_never_walked_into(tmp_path):
    put(event(tmp_path) / "a.jpg")
    put(tmp_path / "____INGEST_PIPELINE" / "INBOX" / f"{DAY} Loose" / "b.jpg")
    put(tmp_path / "2024" / "__LOGS" / f"{DAY} Journal" / "c.jpg")
    put(tmp_path / "2024" / "03. March" / "__EMPTY_SUBFOLDERS" / f"{DAY} Gone" / "d.jpg")
    assert leaves(tmp_path) == [event(tmp_path)]


# -- M2: which files -----------------------------------------------------------

def test_covers_every_depth_and_excludes_the_three_folders(tmp_path):
    folder = event(tmp_path)
    put(folder / "IMG_1.jpg")
    put(folder / DEFAULT_TAXONOMY["raw"] / "IMG_1.CR3")
    put(folder / DEFAULT_TAXONOMY["raw"] / DEFAULT_TAXONOMY["exif"] / "IMG_1.CR3._exif")
    put(folder / DEFAULT_TAXONOMY["duplicates"] / "IMG_1_DUPE.jpg")
    put(folder / DEFAULT_TAXONOMY["nas_duplicates"] / "IMG_2.jpg")
    put(folder / DEFAULT_TAXONOMY["hashes"] / "other-record.txt")
    seen, skipped = hm.survey_folder(folder, {}, [])
    assert [item.path for item in seen] == [
        "IMG_1.jpg", "__RAW/IMG_1.CR3", "__RAW/__EXIF/IMG_1.CR3._exif"]
    assert skipped == []


def test_a_configured_folder_name_is_followed(tmp_path):
    folder = event(tmp_path)
    put(folder / "a.jpg")
    put(folder / "_dupes" / "b.jpg")
    seen, _ = hm.survey_folder(folder, {"taxonomy": {"duplicates": "_dupes"}}, [])
    assert [item.path for item in seen] == ["a.jpg"]


def test_a_name_that_cannot_be_a_row_is_reported_not_written(tmp_path):
    folder = event(tmp_path)
    put(folder / "ok.jpg")
    if sys.platform == "win32":
        return  # Windows cannot make such a name; the guard is for a NAS copy
    put(folder / "bad\tname.jpg")
    seen, skipped = hm.survey_folder(folder, {}, [])
    assert [item.path for item in seen] == ["ok.jpg"]
    assert skipped and skipped[0][0] == "bad\tname.jpg"


# -- M3: format ----------------------------------------------------------------

def test_format_header_columns_lf_and_ordinal_order(tmp_path):
    folder = event(tmp_path)
    put(folder / "b.jpg", b"bb", mtime=2_000_000_000)
    put(folder / "B_2.jpg", b"BB", mtime=1_000_000_000)      # uppercase sorts first, ordinal
    put(folder / "__RAW" / "a.CR3", b"a", mtime=3_000_000_000)
    plan = hm.plan_and_hash(folder, {}, [])
    lines = plan.text.split("\n")
    assert lines[0] == "# archive-manifest v1"
    assert lines[1] == "path\tsize\tmtime_ns\talgo\tdigest"
    assert [line.split("\t")[0] for line in lines[2:-1]] == ["B_2.jpg", "__RAW/a.CR3", "b.jpg"]
    assert lines[2] == f"B_2.jpg\t2\t1000000000\tmd5\t{md5(b'BB')}"
    assert plan.text.endswith("\n") and "\r" not in plan.text


def test_two_runs_over_unchanged_files_write_identical_bytes(tmp_path):
    folder = event(tmp_path)
    put(folder / "a.jpg", b"a")
    first = hm.plan_and_hash(folder, {}, [])
    hm.write_manifest(folder, {}, first.text)
    second = hm.plan_and_hash(folder, {}, [])
    assert second.text == first.text
    assert second.status == "unchanged"


# -- M4/M5: rows are advisory --------------------------------------------------

def _sealed(tmp_path, data=b"a", mtime=1_700_000_000_000_000_000):
    folder = event(tmp_path)
    put(folder / "a.jpg", data, mtime=mtime)
    hm.write_manifest(folder, {}, hm.plan_and_hash(folder, {}, []).text)
    return folder


def test_a_trusted_row_is_not_rehashed(tmp_path):
    folder = _sealed(tmp_path)
    calls = []
    plan = hm.plan_folder(folder, {}, [], hasher=lambda path: calls.append(path) or "never")
    assert calls == [] and plan.reused == 1 and plan.to_hash == 0


def test_mtime_is_compared_at_whole_seconds(tmp_path):
    folder = _sealed(tmp_path, mtime=1_700_000_000_000_000_000)
    os.utime(folder / "a.jpg", ns=(1_700_000_000_900_000_000,) * 2)   # same second
    assert hm.plan_folder(folder, {}, []).to_hash == 0
    os.utime(folder / "a.jpg", ns=(1_700_000_001_000_000_000,) * 2)   # next second
    assert hm.plan_folder(folder, {}, []).to_hash == 1


def test_a_size_change_is_rehashed(tmp_path):
    folder = _sealed(tmp_path)
    put(folder / "a.jpg", b"longer", mtime=1_700_000_000_000_000_000)
    plan = hm.plan_and_hash(folder, {}, [])
    assert plan.to_hash == 1 and plan.status == "changed"
    assert md5(b"longer") in plan.text


def test_a_row_with_an_unknown_algo_is_rehashed_and_never_an_error(tmp_path):
    folder = _sealed(tmp_path)
    path = hm.manifest_path(folder, {})
    path.write_text(path.read_text().replace("\tmd5\t", "\tsha256\t"), encoding="utf-8")
    plan = hm.plan_and_hash(folder, {}, [])
    assert plan.to_hash == 1 and "\tmd5\t" in plan.text


def test_a_gone_file_drops_its_row_and_a_new_file_gets_one(tmp_path):
    folder = _sealed(tmp_path)
    (folder / "a.jpg").unlink()
    put(folder / "b.jpg", b"b")
    plan = hm.plan_and_hash(folder, {}, [])
    assert plan.dropped == 1 and plan.to_hash == 1
    assert "a.jpg" not in plan.text and "b.jpg" in plan.text


def test_a_damaged_manifest_is_read_as_empty_not_as_an_error(tmp_path):
    folder = event(tmp_path)
    put(folder / "a.jpg")
    manifest = hm.manifest_path(folder, {})
    manifest.parent.mkdir()
    manifest.write_bytes(b"\xff\xfe garbage")
    plan = hm.plan_and_hash(folder, {}, [])
    assert plan.to_hash == 1 and plan.status == "new"


# -- M6: write ------------------------------------------------------------------

def test_write_replaces_through_a_temp_file_and_leaves_none_behind(tmp_path):
    folder = event(tmp_path)
    put(folder / "a.jpg")
    target = hm.write_manifest(folder, {}, "one\n")
    assert target.read_text() == "one\n"
    hm.write_manifest(folder, {}, "two\n")                    # replaces: the M6 exception
    assert target.read_text() == "two\n"
    assert sorted(p.name for p in target.parent.iterdir()) == ["manifest.tsv"]


def test_a_dry_plan_reads_no_file_and_writes_nothing(tmp_path):
    folder = event(tmp_path)
    put(folder / "a.jpg")
    plan = hm.plan_folder(folder, {}, [])
    assert plan.text is None and plan.status == "new" and plan.to_hash == 1
    assert not (folder / DEFAULT_TAXONOMY["hashes"]).exists()


# -- M8: the manifest travels with its folder ----------------------------------

def test_renaming_the_folder_does_not_invalidate_the_manifest(tmp_path):
    folder = _sealed(tmp_path)
    moved = folder.with_name(f"{DAY} Renamed")
    folder.rename(moved)
    plan = hm.plan_folder(moved, {}, [])
    assert plan.status == "unchanged" and plan.to_hash == 0


# -- the tool: T3 --------------------------------------------------------------

def test_the_tool_is_a_dry_run_unless_applied(tmp_path, capsys):
    folder = event(tmp_path)
    put(folder / "a.jpg")
    assert tool.main([str(tmp_path)]) == 0
    assert not (folder / DEFAULT_TAXONOMY["hashes"]).exists()
    assert not (tmp_path / "__LOGS").exists()
    assert "1 new" in capsys.readouterr().out


def test_apply_writes_journals_and_a_second_run_is_all_unchanged(tmp_path, capsys):
    folder = event(tmp_path)
    put(folder / "a.jpg", b"a")
    assert tool.main([str(tmp_path), "--apply"]) == 0
    assert hm.manifest_path(folder, {}).is_file()
    journals = list((tmp_path / "__LOGS").glob("_hash_manifests_journal_*.jsonl"))
    assert len(journals) == 1 and '"event": "manifest"' in journals[0].read_text()
    capsys.readouterr()
    assert tool.main([str(tmp_path), "--apply"]) == 0
    assert "1 unchanged" in capsys.readouterr().out


def test_the_tool_refuses_a_missing_target(tmp_path):
    assert tool.main([str(tmp_path / "nope")]) == 2
