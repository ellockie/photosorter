"""Steps 2 and 4: reuniting companions with their subjects, and the legacy
``__VIDEOS`` migration (S5/V1/V4/V8).

Mirrors ``tools/restructure/reconcile_step.py``.
"""

from pathlib import Path

import pytest

from tests.restructure_support import (
    config, fake_grouper, make_archive, make_event, make_run, run, tool,
)  # noqa: F401 -- fixtures are found by name

# --------------------------------------------------------------------------
# Steps 2 and 4 -- reuniting companions and sidecars
# --------------------------------------------------------------------------

RAW_STEM = "2026-07-15_(Wed)__08.14.02"


def build_stranded(root, year="2026"):
    """Two defects the reconcile step exists for, in one month folder.

    * a RAW whose representative the grouper moved into a sibling sub-event,
      left behind in the original event folder's ``__RAW``;
    * a RAW's sidecar in the dated folder's own ``__EXIF``, one level above
      where X10 puts it.
    """
    month = root / year / "07. July"
    event = month / f"{RAW_STEM} - __TO_SPLIT__(i=1)"
    (event / "__RAW").mkdir(parents=True)
    (event / "__EXIF").mkdir(parents=True)
    (event / f"{RAW_STEM}__f1.7__SG23U.jpg").write_bytes(b"jpg")
    (event / "__RAW" / f"{RAW_STEM}__RAW__f1.7__SG23U.CR2").write_bytes(b"raw")
    (event / "__EXIF" / f"{RAW_STEM}__RAW__f1.7__SG23U.CR2._exif").write_bytes(b"e")

    moved_stem = "2026-07-16_(Thu)__10.00.00"
    orphan_event = month / f"{moved_stem} - __TO_SPLIT__(i=0)"
    (orphan_event / "__RAW").mkdir(parents=True)
    (orphan_event / "__RAW" / f"{moved_stem}__RAW__f2.8__6D.CR2").write_bytes(b"raw")
    sub_event = month / f"{moved_stem} - Pier walk"
    sub_event.mkdir(parents=True)
    (sub_event / f"{moved_stem}__f2.8__6D.jpg").write_bytes(b"jpg")
    return event, orphan_event, sub_event


def test_a_stranded_companion_follows_its_representative(tmp_path, config):
    root = make_archive(tmp_path)
    _event, orphan_event, sub_event = build_stranded(root)
    assert run(str(root), "--steps", "2", "--apply", "--yes") == 0
    landed = sub_event / "__RAW" / "2026-07-16_(Thu)__10.00.00__RAW__f2.8__6D.CR2"
    assert landed.is_file()
    assert not (orphan_event / "__RAW").exists()          # emptied and pruned
    assert orphan_event.is_dir()                          # T1: never deleted


def test_a_sidecar_moves_down_beside_its_subject(tmp_path, config):
    root = make_archive(tmp_path)
    event, _orphan, _sub = build_stranded(root)
    assert run(str(root), "--steps", "2", "--apply", "--yes") == 0
    name = f"{RAW_STEM}__RAW__f1.7__SG23U.CR2._exif"
    assert (event / "__RAW" / "__EXIF" / name).is_file()  # X10
    assert not (event / "__EXIF" / name).exists()


def test_reconcile_dry_run_writes_nothing(tmp_path, config, capsys):
    root = make_archive(tmp_path)
    event, orphan_event, sub_event = build_stranded(root)
    before = sorted(str(path) for path in root.rglob("*"))
    assert run(str(root), "--steps", "2") == 1
    assert sorted(str(path) for path in root.rglob("*")) == before
    out = capsys.readouterr().out
    assert "2 file(s) to move" in out
    assert "Nothing was changed" in out


def test_reconcile_is_idempotent(tmp_path, config):
    root = make_archive(tmp_path)
    build_stranded(root)
    assert run(str(root), "--steps", "2", "--apply", "--yes") == 0
    settled = sorted(str(path) for path in root.rglob("*"))
    # Second run: nothing left to do, and nothing pending either.
    assert run(str(root), "--steps", "2") == 0
    assert sorted(str(path) for path in root.rglob("*")) == settled


def make_raw_without_sidecar(root):
    day = make_event(root, "2026-07-15_(Wed)__08.14.02 - RAW only", images=0)
    raw_dir = day / "__RAW"
    raw_dir.mkdir()
    raw = raw_dir / f"{RAW_STEM}__RAW__f1.7__SG23U.CR2"
    raw.write_bytes(b"raw")
    return raw


def test_restructure_generates_and_places_a_missing_raw_sidecar(
        tmp_path, config, monkeypatch, capsys):
    root = make_archive(tmp_path)
    raw = make_raw_without_sidecar(root)
    config["raw_sidecar_generation"]["enabled"] = True

    def fake_generate(targets, _exiftool, log):
        assert targets == [raw]
        temporary = Path(str(raw) + "._exif")
        temporary.write_bytes(b"exiftool output")
        return tool.exif_sidecars.GenerationReport(
            requested=1, created=[temporary])

    monkeypatch.setattr(
        tool.exif_sidecars, "generate_adjacent_sidecars", fake_generate)

    assert run(str(root), "--steps", "2", "--apply", "--yes") == 0

    sidecar = raw.parent / "__EXIF" / f"{raw.name}._exif"
    assert sidecar.read_bytes() == b"exiftool output"
    assert not Path(str(raw) + "._exif").exists()
    out = capsys.readouterr().out
    assert "Generated and placed 1/1 RAW sidecar" in out
    assert "has no sidecar" not in out


def test_raw_sidecar_generation_is_only_planned_in_a_dry_run(
        tmp_path, config, monkeypatch, capsys):
    root = make_archive(tmp_path)
    raw = make_raw_without_sidecar(root)
    config["raw_sidecar_generation"]["enabled"] = True
    monkeypatch.setattr(
        tool.exif_sidecars, "generate_adjacent_sidecars",
        lambda *_args, **_kwargs: pytest.fail("dry run must not invoke ExifTool"))

    assert run(str(root), "--steps", "2") == 1

    assert not (raw.parent / "__EXIF").exists()
    out = capsys.readouterr().out
    assert "1 RAW sidecar(s) to generate" in out
    assert "has no sidecar" not in out


def test_a_raw_exiftool_failure_is_reported_and_the_raw_is_left_untouched(
        tmp_path, config, monkeypatch, capsys):
    root = make_archive(tmp_path)
    raw = make_raw_without_sidecar(root)
    config["raw_sidecar_generation"]["enabled"] = True
    monkeypatch.setattr(
        tool.exif_sidecars, "generate_adjacent_sidecars",
        lambda *_args, **_kwargs: tool.exif_sidecars.GenerationReport(
            requested=1, missing=[raw], errors=1))

    assert run(str(root), "--steps", "2", "--apply", "--yes") == 1

    assert raw.is_file()
    assert not (raw.parent / "__EXIF").exists()
    out = capsys.readouterr().out
    assert str(raw) in out
    assert "has no sidecar" in out


def test_reconcile_never_descends_into_the_ingest_pipeline(tmp_path, config):
    root = make_archive(tmp_path)
    stray = root / "____INGEST_PIPELINE" / "2026-07-15_(Wed)__08.14.02 - Day"
    (stray / "__EXIF").mkdir(parents=True)
    (stray / "shot.jpg").write_bytes(b"jpg")
    sidecar = stray / "__EXIF" / "shot.jpg._exif"
    sidecar.write_bytes(b"e")
    build_stranded(root)
    assert run(str(root), "--steps", "2", "--apply", "--yes") == 0
    assert sidecar.is_file()                              # untouched, P1/§0


def test_dated_folders_skips_month_and_taxonomy_folders(tmp_path, config):
    root = make_archive(tmp_path)
    event, orphan_event, sub_event = build_stranded(root)
    found = tool.dated_folders(make_run(root, config))
    assert set(found) == {event, orphan_event, sub_event}


def test_reconcile_runs_before_and_after_grouping(tmp_path, config, fake_grouper):
    """Steps 2 and 4 are the same engine, on either side of the GUI."""
    numbers = [number for number, _title, _action, _repeats in tool.STEPS]
    titles = {number: title for number, title, _a, _r in tool.STEPS}
    repeats = {number: repeated for number, _t, _a, repeated in tool.STEPS}
    assert numbers == [0, 1, 2, 3, 4, 5, 6, 7, 8]
    # Re-timing runs first, so steps 1 and 5 recompute folder times (N3) and
    # step 6 the group spans (C11) from the stamps it wrote.
    assert "re-time" in titles[0].lower() and repeats[0] is None
    assert "companions" in titles[2].lower()
    assert "companions" in titles[4].lower()
    assert TO_SPLIT_IN_TITLE in titles[3]
    # 4 repeats 2 and 5 repeats 1, which is what a dry run skips.
    assert repeats[4] == 2 and repeats[5] == 1
    assert repeats[1] is None and repeats[2] is None and repeats[3] is None


TO_SPLIT_IN_TITLE = "__TO_SPLIT__"


def test_the_engine_is_the_pipelines_own(tmp_path, config):
    """T8: one implementation, loaded rather than restated."""
    from src.pipeline_stages import companion_matching

    assert tool.matching.reconcile_folder.__doc__ == \
        companion_matching.reconcile_folder.__doc__
    assert tool.matching.place_companions.__doc__ == \
        companion_matching.place_companions.__doc__


# --------------------------------------------------------------------------
# Legacy __VIDEOS migration (ARCHIVE_STANDARD.md S5/V1/V4/V8)
# --------------------------------------------------------------------------

VIDEO_NAME = "2026-07-15_(Wed)__10.11.12__fNA__T---__LNA__I---s__NOID.mp4"


def test_legacy_videos_move_up_with_sidecars_and_previews_then_park_the_folder(
        tmp_path, config):
    root = make_archive(tmp_path)
    event = make_event(root, "2026-07-15_(Wed)__08.14.02 - Videos", images=0)
    legacy = event / "__Videos"              # historical casing is accepted
    legacy_exif = legacy / "__EXIF"
    legacy_previews = legacy / "__PREVIEWS"
    legacy_exif.mkdir(parents=True)
    legacy_previews.mkdir()
    (legacy / VIDEO_NAME).write_bytes(b"video")
    (legacy_exif / f"{VIDEO_NAME}._exif").write_text(
        "Date/Time Original              : 2026:07:15 10:11:12\n",
        encoding="iso-8859-1")
    (legacy_previews / f"{VIDEO_NAME}.lrv").write_bytes(b"preview")

    assert run(str(root), "--steps", "2", "--apply", "--yes") == 0

    assert (event / VIDEO_NAME).read_bytes() == b"video"
    assert (event / "__EXIF" / f"{VIDEO_NAME}._exif").is_file()
    assert (event / "__PREVIEWS" / f"{VIDEO_NAME}.lrv").is_file()
    assert (event.parent / "__EMPTY_SUBFOLDERS" / "__Videos").is_dir()
    assert not legacy.exists()


def test_an_unstamped_legacy_video_is_named_from_intrinsic_metadata(
        tmp_path, config, monkeypatch):
    root = make_archive(tmp_path)
    event = make_event(root, "2026-07-15_(Wed)__08.14.02 - Videos", images=0)
    legacy = event / "__VIDEOS"
    legacy.mkdir()
    video = legacy / "MVI_0042.MOV"
    video.write_bytes(b"video")
    monkeypatch.setattr(
        tool.exif_sidecars, "read_metadata_text",
        lambda *_args: (
            "[QuickTime]\n"
            "Create Date                     : 2026:07:15 10:11:12\n"
            "Camera Model Name               : Mystery Camera\n"))

    assert run(str(root), "--steps", "2", "--apply", "--yes") == 0

    renamed = event / VIDEO_NAME.replace(".mp4", ".mov")
    assert renamed.read_bytes() == b"video"
    assert (event / "__EXIF" / f"{renamed.name}._exif").is_file()
    assert (event.parent / "__EMPTY_SUBFOLDERS" / "__VIDEOS").is_dir()


def test_an_unstamped_video_uses_and_renames_a_sidecar_already_in_event_exif(
        tmp_path, config, monkeypatch):
    root = make_archive(tmp_path)
    event = make_event(root, "2026-07-15_(Wed)__08.14.02 - Videos", images=0)
    legacy = event / "__VIDEOS"
    event_exif = event / "__EXIF"
    legacy.mkdir()
    event_exif.mkdir()
    video = legacy / "MVI_0042.MOV"
    video.write_bytes(b"video")
    old_sidecar = event_exif / "MVI_0042.MOV._exif"
    old_sidecar.write_text(
        "Create Date                     : 2026:07:15 10:11:12\n",
        encoding="iso-8859-1")
    monkeypatch.setattr(
        tool.exif_sidecars, "read_metadata_text",
        lambda *_args: pytest.fail("the existing sidecar has the timestamp"))

    assert run(str(root), "--steps", "2", "--apply", "--yes") == 0

    renamed = event / VIDEO_NAME.replace(".mp4", ".mov")
    assert renamed.is_file()
    assert not old_sidecar.exists()
    assert (event_exif / f"{renamed.name}._exif").is_file()
    assert (event.parent / "__EMPTY_SUBFOLDERS" / "__VIDEOS").is_dir()


def test_filesystem_time_does_not_date_a_video_and_its_companions_follow(
        tmp_path, config, monkeypatch, capsys):
    root = make_archive(tmp_path)
    event = make_event(root, "2026-07-15_(Wed)__08.14.02 - Videos", images=0)
    legacy = event / "__VIDEOS"
    legacy.mkdir()
    video = legacy / "VID_unknown.MP4"
    video.write_bytes(b"video")
    preview = legacy / "VID_unknown.LRV"
    preview.write_bytes(b"preview")
    monkeypatch.setattr(
        tool.exif_sidecars, "read_metadata_text",
        lambda *_args: "File Modification Date/Time     : 2026:07:15 10:11:12\n")

    assert run(str(root), "--steps", "2", "--apply", "--yes") == 0

    review = event / "__VIDEOS_TO_RENAME"
    tagged = review / "__TO_RENAME__VID_unknown.MP4"
    assert tagged.read_bytes() == b"video"
    assert (review / "__PREVIEWS" / f"{tagged.name}.lrv").read_bytes() == b"preview"
    assert (review / "__EXIF" / f"{tagged.name}._exif").is_file()
    assert (event.parent / "__EMPTY_SUBFOLDERS" / "__VIDEOS").is_dir()
    assert "no intrinsic capture time" in capsys.readouterr().out


def test_an_already_empty_legacy_video_folder_is_parked_at_month_level(
        tmp_path, config):
    root = make_archive(tmp_path)
    event = make_event(root, "2026-07-15_(Wed)__08.14.02 - Videos", images=0)
    legacy = event / "__Videos"
    (legacy / "an empty nested folder").mkdir(parents=True)

    assert run(str(root), "--steps", "2", "--apply", "--yes") == 0

    parked = event.parent / "__EMPTY_SUBFOLDERS" / "__Videos"
    assert (parked / "an empty nested folder").is_dir()
    assert not legacy.exists()


def test_an_exiftool_failure_never_means_a_video_is_undatable(
        tmp_path, config, monkeypatch):
    root = make_archive(tmp_path)
    event = make_event(root, "2026-07-15_(Wed)__08.14.02 - Videos", images=0)
    legacy = event / "__VIDEOS"
    legacy.mkdir()
    video = legacy / "unknown.mov"
    video.write_bytes(b"video")

    def unavailable(*_args):
        raise FileNotFoundError("ExifTool missing")

    monkeypatch.setattr(tool.exif_sidecars, "read_metadata_text", unavailable)

    assert run(str(root), "--steps", "2", "--apply", "--yes") == 1
    assert video.is_file()
    assert not (event / "__VIDEOS_TO_RENAME").exists()
    assert not (event.parent / "__EMPTY_SUBFOLDERS").exists()


def test_legacy_video_migration_dry_run_reads_metadata_but_writes_nothing(
        tmp_path, config, monkeypatch, capsys):
    root = make_archive(tmp_path)
    event = make_event(root, "2026-07-15_(Wed)__08.14.02 - Videos", images=0)
    legacy = event / "__VIDEOS"
    legacy.mkdir()
    video = legacy / "MVI_0042.MOV"
    video.write_bytes(b"video")
    inspected = []

    def metadata(target, _exiftool):
        inspected.append(target)
        return "Create Date                     : 2026:07:15 10:11:12\n"

    monkeypatch.setattr(tool.exif_sidecars, "read_metadata_text", metadata)

    assert run(str(root), "--steps", "2") == 1

    assert inspected == [video]
    assert video.is_file()
    assert not (event / VIDEO_NAME.replace(".mp4", ".mov")).exists()
    assert not (event / "__EXIF").exists()
    assert not (event.parent / "__EMPTY_SUBFOLDERS").exists()
    assert "Nothing was changed" in capsys.readouterr().out
