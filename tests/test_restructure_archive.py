"""The restructuring front door: the eight steps, the target rules, the guards.

Every test here passes an explicit target under ``tmp_path``. The tool's
default target is the real archive (``c:\\__PHOTOS\\2026``) and step 1 renames
with bare ``os.rename``, so it is not covered by the ``src.core`` sandbox guard
in conftest: a test that omitted the target would restructure the live archive.

The grouper is faked with the running interpreter and a ``main.py`` that
appends the folder it was handed to a log, so the launch path is exercised for
real -- argument vector, working directory, exit code -- without a GUI.
"""

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

TOOL_PATH = Path(__file__).resolve().parent.parent / "tools" / "restructure_archive.py"


def _load_tool():
    spec = importlib.util.spec_from_file_location("restructure_archive", TOOL_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tool = _load_tool()


# --------------------------------------------------------------------------
# Fixtures
# --------------------------------------------------------------------------

def make_archive(tmp_path, *, year="2026", ingest=True):
    """A root holding one year tree, and the out-of-scope entries beside it."""
    root = tmp_path / "__PHOTOS_BACKUP"
    month = root / year / "07. July"
    month.mkdir(parents=True)
    if ingest:
        inbox = root / "____INGEST_PIPELINE" / "INBOX"
        inbox.mkdir(parents=True)
        (inbox / "2026-07-19__21.29.04.jpg").write_bytes(b"x")
    return root


def make_event(root, name, year="2026", images=1):
    folder = root / year / "07. July" / name
    folder.mkdir(parents=True, exist_ok=True)
    for index in range(images):
        (folder / ("2026-07-15_(Wed)_08.14.0%d__f1.7.jpg" % index)).write_bytes(b"x")
    return folder


@pytest.fixture
def fake_grouper(tmp_path):
    """An installation the tool will accept, that records what it was opened on.

    ``sys.executable`` stands in for the grouper's virtualenv, so the launch is
    a real subprocess: if the argument vector or the working directory were
    wrong, the log would come back wrong or empty.
    """
    project = tmp_path / "grouper-project"
    project.mkdir()
    log = tmp_path / "opened.log"
    (project / "main.py").write_text(
        "import sys\n"
        "open(%r, 'a', encoding='utf-8').write(sys.argv[1] + '\\n')\n"
        % str(log),
        encoding="utf-8")
    return {"python": sys.executable, "project_path": str(project),
            "max_folders": 0, "_log": log}


def opened_folders(fake_grouper):
    log = fake_grouper["_log"]
    if not log.is_file():
        return []
    return [Path(line) for line in log.read_text(encoding="utf-8").splitlines() if line]


@pytest.fixture
def config(monkeypatch, fake_grouper):
    """Point the tool's config reader at the fake grouper, not config.json."""
    settings = {"screenshot_grouping": fake_grouper,
                "paths": {"root_folder": "c:\\__PHOTOS"},
                "retry": {"attempts": 1, "delay_seconds": 0},
                # Step 1 needs these to count a folder's media and date it from
                # its earliest file; without them every folder looks empty.
                "extensions": {"lossy_images": [".jpg", ".jpeg"],
                               "other_images": [".png"],
                               "raw_images": [".cr2"],
                               "videos": [".mp4", ".mov"],
                               "sidecars": ["._exif"]},
                "legacy": {"date_folder_suffix": " - 1. ######",
                           "day_boundary_time": "04.44.44"},
                # Existing reconciliation tests isolate matching/moving. Tests
                # for the new ExifTool repair explicitly enable this pass.
                "raw_sidecar_generation": {"enabled": False}}
    monkeypatch.setattr(tool.canonicalise, "_config", lambda: settings)
    # Step 0 reads the repo's timezone.json; a test archive must not be re-timed
    # by whatever the user has recorded there.
    monkeypatch.setattr(tool.retime_step, "TIMEZONE_PATH", tool.REPO_ROOT / "tests" / "fixtures" / "no_timezone.json")
    return settings


def run(*argv):
    return tool.main(list(argv))


# --------------------------------------------------------------------------
# Target resolution
# --------------------------------------------------------------------------

def test_a_target_that_is_not_an_archive_is_refused(tmp_path, config, capsys):
    plain = tmp_path / "holiday snaps"
    plain.mkdir()
    assert run(str(plain), "--apply", "--yes") == 2
    assert "does not look like an archive" in capsys.readouterr().out


def test_force_target_overrides_the_archive_check(tmp_path, config):
    plain = tmp_path / "holiday snaps"
    plain.mkdir()
    assert run(str(plain), "--force-target", "--steps", "1") == 0


def test_a_missing_target_is_an_error(tmp_path, config, capsys):
    assert run(str(tmp_path / "nowhere"), "--steps", "1") == 2
    assert "not a folder" in capsys.readouterr().out


def make_junction(link, target):
    """A Windows junction, or None where one cannot be made.

    Junctions need no elevation, unlike symlinks, which is why they are the
    reparse point a share is realistically booby-trapped with.
    """
    if os.name != "nt":
        return None
    result = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)],
                            capture_output=True)
    return link if result.returncode == 0 else None


def test_a_junction_target_is_refused(tmp_path, config, capsys):
    root = make_archive(tmp_path)
    link = make_junction(tmp_path / "link", root)
    if link is None:
        pytest.skip("junctions cannot be created here")
    # The trap this closes: a junction is not a symlink on Windows, so both
    # Path.is_symlink() and os.path.islink() say False for one.
    assert not Path(link).is_symlink()
    assert not os.path.islink(str(link))
    assert tool.path_is_reparse_point(Path(link))
    assert run(str(link), "--steps", "1", "--apply", "--yes") == 2
    assert "reparse point" in capsys.readouterr().out


def test_a_folder_inside_a_year_tree_is_an_archive(tmp_path, config):
    root = make_archive(tmp_path)
    assert tool.looks_like_an_archive(root / "2026" / "07. July")


def test_an_archive_root_is_restricted_to_its_year_trees(tmp_path, config, capsys):
    root = make_archive(tmp_path)
    (root / "2019").mkdir()
    trees = tool.scan_roots(root, lambda key, message: None)
    assert [path.name for path in trees] == ["2019", "2026"]
    # The ingest pipeline holds files still in flight (ARCHIVE_STANDARD P1).
    assert all("INGEST" not in str(path) for path in trees)


def test_a_year_folder_is_its_own_only_tree(tmp_path, config):
    root = make_archive(tmp_path)
    assert tool.scan_roots(root / "2026", lambda key, message: None) == [root / "2026"]


def test_explicit_year_descends_into_an_explicitly_named_root(tmp_path, config):
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed) - 1. ######")
    parser_args = tool.build_parser().parse_args([str(root), "--year", "2026"])
    parser_args.year_given = True
    target, error = tool.resolve_run_target(parser_args, lambda key, message: None)
    assert error is None
    assert target == root / "2026"


def test_default_year_does_not_redirect_a_named_target(tmp_path, config):
    root = make_archive(tmp_path)
    parser_args = tool.build_parser().parse_args([str(root)])
    parser_args.year_given = False
    target, error = tool.resolve_run_target(parser_args, lambda key, message: None)
    assert error is None
    assert target == root


# --------------------------------------------------------------------------
# --year ALL (PS-6)
# --------------------------------------------------------------------------

def make_years(tmp_path, *years):
    """A root holding one month folder per named year, and one ingest pipeline."""
    root = make_archive(tmp_path, year=years[0])
    for year in years[1:]:
        make_archive(tmp_path, year=year, ingest=False)
    return root


def resolve(*argv):
    """The target ``argv`` lands on, with the ``--year`` bookkeeping main does."""
    parser_args = tool.build_parser().parse_args(list(argv))
    parser_args.year_given = any(
        item == "--year" or item.startswith("--year=") for item in argv
    )
    return tool.resolve_run_target(parser_args, lambda key, message: None)


def test_year_all_is_a_sentinel_not_a_number():
    assert tool.build_parser().parse_args(["--year", "ALL"]).year == tool.ALL_YEARS
    # Typed in a hurry: a year is digits, so nothing else can be mistaken for it.
    assert tool.build_parser().parse_args(["--year", "all"]).year == tool.ALL_YEARS
    assert tool.build_parser().parse_args(["--year", "2024"]).year == 2024


def test_a_year_that_is_neither_a_number_nor_all_is_refused(capsys):
    with pytest.raises(SystemExit):
        tool.build_parser().parse_args(["--year", "2O24"])
    assert "neither a year nor ALL" in capsys.readouterr().err


def test_year_all_does_not_descend_into_a_named_root(tmp_path, config):
    root = make_years(tmp_path, "2019", "2026")
    target, error = resolve(str(root), "--year", "ALL")
    assert error is None
    # Not root/"ALL", and not one of the years either: the root itself, which
    # years_to_run then opens up.
    assert target == root


def test_year_all_with_no_target_is_the_configured_root_itself(tmp_path, config):
    root = make_years(tmp_path, "2019", "2026")
    config["paths"]["root_folder"] = str(root)
    target, error = resolve("--year", "ALL")
    assert error is None
    assert target == root


def test_years_to_run_lists_the_years_the_root_holds_oldest_first(tmp_path, config):
    root = make_years(tmp_path, "2026", "2019", "2021")
    years, error = tool.years_to_run(root, lambda key, message: None)
    assert error is None
    assert [path.name for path in years] == ["2019", "2021", "2026"]
    # The ingest pipeline holds files still in flight (ARCHIVE_STANDARD P1).
    assert all("INGEST" not in str(path) for path in years)


def test_years_to_run_on_a_year_folder_is_that_one_year(tmp_path, config):
    root = make_years(tmp_path, "2019", "2026")
    years, error = tool.years_to_run(root / "2026", lambda key, message: None)
    assert error is None
    assert years == [root / "2026"]


def test_year_all_needs_a_root_that_holds_years(tmp_path, config):
    root = make_years(tmp_path, "2026")
    years, error = tool.years_to_run(root / "2026" / "07. July",
                                     lambda key, message: None)
    assert years is None
    assert "holds none" in error


def test_year_all_on_a_folder_holding_no_years_refuses_the_run(tmp_path, config,
                                                               capsys):
    root = make_years(tmp_path, "2026")
    assert run(str(root / "2026" / "07. July"), "--year", "ALL", "--steps", "1") == 2
    printed = capsys.readouterr().out
    assert "--year ALL needs an archive root" in printed
    assert "NOTHING RAN" in printed


def test_year_all_runs_every_year_and_closes_with_one_verdict(tmp_path, config,
                                                              capsys):
    root = make_years(tmp_path, "2019", "2026")
    assert run(str(root), "--year", "ALL", "--steps", "1") == 0
    printed = capsys.readouterr().out
    assert "2 year tree(s) to run" in printed
    assert "YEAR 2019  (1 of 2)" in printed
    assert "YEAR 2026  (2 of 2)" in printed
    assert "ALL YEARS" in printed
    assert "ALL CLEAR -- 2 YEAR(S)" in printed


def test_year_all_journals_each_year_under_its_own_tree(tmp_path, config,
                                                        fake_grouper):
    """A year's journal lives under that year (J1), not pooled at the root.

    The stamp is only to the second and small trees finish inside one, so a
    shared __LOGS would interleave two years into a single file.
    """
    root = make_years(tmp_path, "2019", "2026")
    make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=1)", year="2026")
    assert run(str(root), "--year", "ALL", "--apply", "--yes") == 0
    assert list((root / "__LOGS").glob("*.jsonl")) == []
    for year in ("2019", "2026"):
        journals = list((root / year / "__LOGS").glob("_restructure_journal_*.jsonl"))
        assert len(journals) == 1, year
        records = [json.loads(line) for line
                   in journals[0].read_text(encoding="utf-8").splitlines()]
        assert records[0]["event"] == "run_started"
        assert records[0]["target"] == str(root / year)
        assert records[-1]["event"] == "run_finished"
        # Nothing from the other year leaked into this file.
        assert {record.get("target") for record in records} <= {str(root / year), None}


def test_a_years_logs_folder_is_never_reported_as_a_year_child(tmp_path, config,
                                                               capsys):
    """P3 admits only month folders under a year -- __LOGS is the exception.

    Without the exemption every run after the first would flag the folder its
    own journal sits in, forever.
    """
    root = make_years(tmp_path, "2026")
    stale = root / "2026" / "__LOGS"
    stale.mkdir()
    (stale / "_restructure_journal_2026_2026-09-05_(Sat)__16.48.03.jsonl").write_text(
        "{}\n", encoding="utf-8")
    assert run(str(root / "2026"), "--steps", "7") == 0
    printed = capsys.readouterr().out
    assert "P3" not in printed
    assert "__LOGS" not in printed


def test_a_year_that_stops_does_not_stop_the_years_after_it(tmp_path, config,
                                                            capsys, monkeypatch):
    """Separate trees, separate journals: 2019 failing says nothing about 2024."""
    root = make_years(tmp_path, "2019", "2026")
    entered = []

    def stop_on_2019(run_state):
        entered.append(run_state.target.name)
        return 2 if run_state.target.name == "2019" else 0

    monkeypatch.setattr(tool.runner, "STEPS",
                        [(1, "Canonicalise names", stop_on_2019, None)])
    assert run(str(root), "--year", "ALL", "--steps", "1") == 2
    assert entered == ["2019", "2026"]
    printed = capsys.readouterr().out
    # A step that could not run is an issue like any other, and the whole-run
    # verdict counts them across the years exactly as one year's does.
    assert "1 ISSUE(S) ACROSS 1 YEAR(S)" in printed
    assert "2019" in printed and "2026" in printed


def test_year_all_asks_about_a_network_root_once_not_once_per_year(
        tmp_path, config, monkeypatch, fake_grouper):
    """Three years, one prompt: a question asked per year stops being read."""
    root = make_years(tmp_path, "2019", "2021", "2026")
    monkeypatch.setattr(tool.canonicalise, "drive_is_network", lambda path: True)
    asked = []

    def record(question, assume_yes, colour, report):
        asked.append(question)
        return True

    monkeypatch.setattr(tool.runner, "confirm", record)
    assert run(str(root), "--year", "ALL", "--apply", "--steps", "1") == 0
    assert len(asked) == 1
    assert "3 year tree(s)" in asked[0]
    assert str(root) in asked[0]


def test_a_single_year_still_asks_for_itself(tmp_path, config, monkeypatch):
    """The whole-archive shortcut must not answer a plain year's question."""
    root = make_years(tmp_path, "2026")
    monkeypatch.setattr(tool.canonicalise, "drive_is_network", lambda path: True)
    asked = []
    monkeypatch.setattr(
        tool.runner, "confirm",
        lambda question, assume_yes, colour, report: asked.append(question) or False)
    assert run(str(root / "2026"), "--apply", "--steps", "1") == 2
    assert len(asked) == 1


# --------------------------------------------------------------------------
# Finding the folders to group
# --------------------------------------------------------------------------

def make_run(root, config_settings, **overrides):
    argv = [str(root)] + list(overrides.pop("argv", []))
    args = tool.build_parser().parse_args(argv)
    args.year_given = False
    for key, value in overrides.items():
        setattr(args, key, value)
    if args.max_folders is None:
        args.max_folders = 0
    trees = tool.scan_roots(root, lambda key, message: None)
    return tool.Run(args, root, trees, colour=False)


def test_marked_folders_are_found_oldest_day_first(tmp_path, config):
    root = make_archive(tmp_path)
    later = make_event(root, "2026-07-18_(Sat)__09.00.00 - __TO_SPLIT__(i=1)")
    earlier = make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=1)")
    make_event(root, "2026-07-16_(Thu)__10.00.00 - Sopot weekend")
    assert tool.find_to_split_folders(make_run(root, config)) == [earlier, later]


def test_nested_marked_folders_are_found_too(tmp_path, config):
    root = make_archive(tmp_path)
    parent = make_event(root, "2026-07-15_(Wed)__08.14.02 - Sopot weekend")
    child = parent / "2026-07-15_(Wed)__09.00.00 - __TO_SPLIT__(i=1)"
    child.mkdir()
    assert tool.find_to_split_folders(make_run(root, config)) == [child]


def test_the_ingest_pipeline_is_never_scanned(tmp_path, config):
    root = make_archive(tmp_path)
    stray = root / "____INGEST_PIPELINE" / "2026-07-15_(Wed) - __TO_SPLIT__(i=1)"
    stray.mkdir(parents=True)
    assert tool.find_to_split_folders(make_run(root, config)) == []


def test_list_to_split_prints_and_stops(tmp_path, config, capsys):
    root = make_archive(tmp_path)
    folder = make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=1)")
    assert run(str(root), "--list-to-split") == 1
    out = capsys.readouterr().out
    assert str(folder) in out
    assert "1 folder(s) carry" in out


# --------------------------------------------------------------------------
# Is there a point in opening this folder at all?
# --------------------------------------------------------------------------

def test_top_level_media_counts_only_the_top_level(tmp_path, config):
    root = make_archive(tmp_path)
    folder = make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=1)", images=2)
    (folder / "clip.mp4").write_bytes(b"x")
    # Neither of these is in front of the reviewer.
    (folder / "__RAW").mkdir()
    (folder / "__RAW" / "orig.cr2").write_bytes(b"x")
    (folder / "shot._exif").write_text("", encoding="utf-8")
    settings = make_run(root, config).grouping_settings
    assert tool.top_level_media(folder, settings) == (2, 1)


def test_a_folder_emptied_into_subfolders_is_not_worth_opening(tmp_path, config):
    """The video-only day: named "(v=3)" from the subtree, showing nothing."""
    root = make_archive(tmp_path)
    folder = make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(v=3)", images=0)
    videos = folder / "__VIDEOS"
    videos.mkdir()
    for index in range(3):
        (videos / ("clip_%d.mp4" % index)).write_bytes(b"x")
    run_object = make_run(root, config)
    counted, passed_over = tool.partition_groupable([folder], run_object)
    assert counted == []
    assert [path for path, _reason in passed_over] == [folder]
    assert "top level" in passed_over[0][1]


def test_a_top_level_video_is_worth_opening(tmp_path, config):
    """The grouper's grid is "every image and video", so v-only is real work."""
    root = make_archive(tmp_path)
    folder = make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(v=2)", images=0)
    for index in range(2):
        (folder / ("clip_%d.mp4" % index)).write_bytes(b"x")
    counted, passed_over = tool.partition_groupable([folder], make_run(root, config))
    assert counted == [(folder, 0, 2)]
    assert passed_over == []


def test_an_empty_marked_folder_is_not_worth_opening(tmp_path, config):
    root = make_archive(tmp_path)
    folder = make_event(root, "2026-07-15_(Wed)__00.00.00 - __TO_SPLIT__(EMPTY)",
                        images=0)
    counted, passed_over = tool.partition_groupable([folder], make_run(root, config))
    assert counted == []
    assert len(passed_over) == 1


def test_sidecars_alone_are_not_worth_opening(tmp_path, config):
    """A day whose photos left without their sidecars: "._exif" is not media."""
    root = make_archive(tmp_path)
    folder = make_event(root, "2026-07-15_(Wed)__06.19.06 - __TO_SPLIT__(e=2)",
                        images=0)
    for index in range(2):
        (folder / ("shot_%d.jpg._exif" % index)).write_text("", encoding="utf-8")
    counted, passed_over = tool.partition_groupable([folder], make_run(root, config))
    assert counted == []
    assert len(passed_over) == 1


def test_open_all_overrides_the_check(tmp_path, config):
    root = make_archive(tmp_path)
    folder = make_event(root, "2026-07-15_(Wed)__00.00.00 - __TO_SPLIT__(EMPTY)",
                        images=0)
    run_object = make_run(root, config, argv=["--open-all"])
    counted, passed_over = tool.partition_groupable([folder], run_object)
    assert counted == [(folder, 0, 0)]
    assert passed_over == []


def test_showless_folders_are_never_opened(tmp_path, config, fake_grouper, capsys):
    root = make_archive(tmp_path)
    worth = make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=1)")
    empty = make_event(root, "2026-07-18_(Sat)__00.00.00 - __TO_SPLIT__(EMPTY)",
                       images=0)
    assert run(str(root), "--steps", "3", "--apply", "--yes") == 0
    assert opened_folders(fake_grouper) == [worth]
    out = capsys.readouterr().out
    assert "nothing for the grouper to show" in out
    assert empty.name in out                  # said out loud, not dropped


def test_every_marked_folder_showless_is_success_and_opens_nothing(
        tmp_path, config, fake_grouper, capsys):
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed)__00.00.00 - __TO_SPLIT__(EMPTY)", images=0)
    assert run(str(root), "--steps", "3", "--apply", "--yes") == 0
    assert opened_folders(fake_grouper) == []
    assert "all 1 marked folder(s) have an empty top level" in capsys.readouterr().out


def test_a_folder_an_earlier_window_emptied_is_skipped(tmp_path, config,
                                                       fake_grouper, capsys):
    """Splitting a day moves its files down; the batch must notice mid-run."""
    root = make_archive(tmp_path)
    first = make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=1)")
    second = make_event(root, "2026-07-18_(Sat)__09.00.00 - __TO_SPLIT__(i=1)")
    real_run_grouper = tool.grouper.run_grouper

    def empty_the_second(python_exe, project_path, folder):
        if folder == first:
            sub = second / "2026-07-18_(Sat)__09.00.00 - Pier"
            sub.mkdir()
            for path in [p for p in second.iterdir() if p.is_file()]:
                path.rename(sub / path.name)
        return real_run_grouper(python_exe, project_path, folder)

    tool.grouper.run_grouper = empty_the_second
    try:
        assert run(str(root), "--steps", "3", "--apply", "--yes") == 0
    finally:
        tool.grouper.run_grouper = real_run_grouper
    assert opened_folders(fake_grouper) == [first]
    assert "nothing left at its top level" in capsys.readouterr().out


def test_list_to_split_separates_the_two(tmp_path, config, capsys):
    root = make_archive(tmp_path)
    worth = make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=1)")
    make_event(root, "2026-07-18_(Sat)__00.00.00 - __TO_SPLIT__(EMPTY)", images=0)
    assert run(str(root), "--list-to-split") == 1
    out = capsys.readouterr().out
    assert ("%s  [i=1 v=0]" % worth) in out
    assert "2 folder(s) carry the __TO_SPLIT__ marker; 1 worth opening." in out


# --------------------------------------------------------------------------
# Steps 1 and 5 -- parking what the canonicaliser marked EMPTY (H4)
# --------------------------------------------------------------------------

PARKING = "__EMPTY_SUBFOLDERS"


def july_of(root, year="2026"):
    return root / year / "07. July"


def test_an_empty_marked_folder_is_parked_by_the_step_that_marked_it(tmp_path,
                                                                     config):
    root = make_archive(tmp_path)
    folder = make_event(root, "2026-07-15_(Wed)__00.00.00 - __TO_SPLIT__(EMPTY)",
                        images=0)
    assert run(str(root), "--steps", "1", "--apply", "--yes") == 0
    assert not folder.exists()
    assert (july_of(root) / PARKING / folder.name).is_dir()


def test_a_placeholder_holding_nothing_is_marked_and_parked_in_one_run(tmp_path,
                                                                      config):
    """The whole point: noticing and acting on it are the same step."""
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed) - 1. ######", images=0)
    assert run(str(root), "--steps", "1", "--apply", "--yes") == 0
    july = july_of(root)
    assert [path.name for path in july.iterdir()] == [PARKING]
    assert [path.name for path in (july / PARKING).iterdir()] == [
        "2026-07-15_(Wed)__00.00.00 - __TO_SPLIT__(EMPTY)"]


def test_hollow_subfolders_travel_with_the_folder_they_are_in(tmp_path, config):
    root = make_archive(tmp_path)
    folder = make_event(root, "2026-07-15_(Wed)__00.00.00 - __TO_SPLIT__(EMPTY)",
                        images=0)
    (folder / "__RAW").mkdir()
    assert run(str(root), "--steps", "1", "--apply", "--yes") == 0
    parked = july_of(root) / PARKING / "2026-07-15_(Wed)__00.00.00 - __TO_SPLIT__(f=1_EMPTY)"
    assert (parked / "__RAW").is_dir()


def test_a_folder_with_a_file_anywhere_below_it_is_not_parked(tmp_path, config):
    """Emptiness is read off the disk, not off the bracket somebody wrote."""
    root = make_archive(tmp_path)
    folder = make_event(root, "2026-07-15_(Wed)__00.00.00 - __TO_SPLIT__(EMPTY)",
                        images=0)
    (folder / "__VIDEOS").mkdir()
    (folder / "__VIDEOS" / "clip.mp4").write_bytes(b"x")
    assert run(str(root), "--steps", "1", "--apply", "--yes") == 0
    assert not (july_of(root) / PARKING).exists()
    assert list(july_of(root).iterdir()) != []


def test_a_folder_somebody_named_is_parked_too_under_its_own_name(tmp_path,
                                                                  config):
    """What a folder is called decides nothing; H3 parks it as it is called."""
    root = make_archive(tmp_path)
    folder = make_event(root, "2026-07-16_(Thu)__10.00.00 - Sopot weekend",
                        images=0)
    assert run(str(root), "--steps", "1", "--apply", "--yes") == 0
    assert not folder.exists()
    assert (july_of(root) / PARKING / folder.name).is_dir()


def test_a_named_folder_with_one_photo_in_it_stays(tmp_path, config):
    root = make_archive(tmp_path)
    folder = make_event(root, "2026-07-16_(Thu)__08.14.00 - Sopot weekend")
    assert run(str(root), "--steps", "1", "--apply", "--yes") == 0
    assert folder.is_dir()
    assert not (july_of(root) / PARKING).exists()


def test_a_folder_holding_only_a_sidecar_is_not_empty(tmp_path, config):
    """X3: the sidecar is the only record its subject existed. A file is a file."""
    root = make_archive(tmp_path)
    folder = make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(e=1)",
                        images=0)
    exif = folder / "__EXIF"
    exif.mkdir()
    (exif / "2026-07-15_(Wed)__08.14.02__f1.7.jpg._exif").write_text(
        "", encoding="utf-8")
    assert run(str(root), "--steps", "1", "--apply", "--yes") == 0
    assert not (july_of(root) / PARKING).exists()


def test_a_dry_run_says_what_it_would_park_and_moves_nothing(tmp_path, config,
                                                             capsys):
    root = make_archive(tmp_path)
    folder = make_event(root, "2026-07-15_(Wed)__00.00.00 - __TO_SPLIT__(EMPTY)",
                        images=0)
    assert run(str(root), "--steps", "1") == 1
    out = capsys.readouterr().out
    assert "1 empty folder(s) to park in %s" % PARKING in out
    assert folder.is_dir()
    assert not (july_of(root) / PARKING).exists()


def test_a_name_already_parked_gains_a_discriminator(tmp_path, config):
    """N4 keeps both records; N10a's "_2" is what the second one is called."""
    root = make_archive(tmp_path)
    name = "2026-07-15_(Wed)__00.00.00 - __TO_SPLIT__(EMPTY)"
    (july_of(root) / PARKING / name).mkdir(parents=True)
    make_event(root, name, images=0)
    assert run(str(root), "--steps", "1", "--apply", "--yes") == 0
    assert sorted(path.name for path in (july_of(root) / PARKING).iterdir()) == [
        name, name + "_2"]


def test_an_emptied_sub_event_is_parked_inside_its_group(tmp_path, config):
    """H2: a parking area sits where dated folders sit, so it never leaves the level."""
    root = make_archive(tmp_path)
    group = make_event(root, "2026-07-15_(Wed)__08.00.00 - Sopot weekend", images=0)
    child = group / "2026-07-15_(Wed)__09.00.00 - __TO_SPLIT__(EMPTY)"
    child.mkdir()
    assert run(str(root), "--steps", "1", "--apply", "--yes") == 0
    assert (group / PARKING / child.name).is_dir()
    assert not (july_of(root) / PARKING).exists()


def test_a_folder_still_holding_a_dated_child_waits_for_the_next_run(tmp_path,
                                                                     config):
    """H8: parking the children is what makes it a leaf, and a leaf is parkable."""
    root = make_archive(tmp_path)
    parent = make_event(root, "2026-07-15_(Wed)__08.00.00 - __TO_SPLIT__(i=1)",
                        images=0)
    child = parent / "2026-07-15_(Wed)__09.00.00 - __TO_SPLIT__(EMPTY)"
    child.mkdir()
    assert run(str(root), "--steps", "1", "--apply", "--yes") == 0
    # Still in the month, under the name the canonicaliser has just rebuilt --
    # what moved is the child, into the parking area of the folder above it.
    still_there = [path for path in july_of(root).iterdir() if path.is_dir()]
    assert [path.name for path in still_there] == [
        "2026-07-15_(Wed)__08.00.00 - __TO_SPLIT__(f=1_EMPTY)"]
    assert (still_there[0] / PARKING / child.name).is_dir()

    # The next run finds a leaf, and parks it.
    assert run(str(root), "--steps", "1", "--apply", "--yes") == 0
    assert [path.name for path in july_of(root).iterdir()] == [PARKING]
    assert len(list((july_of(root) / PARKING).iterdir())) == 1


def test_parking_is_idempotent(tmp_path, config):
    root = make_archive(tmp_path)
    name = "2026-07-15_(Wed)__00.00.00 - __TO_SPLIT__(EMPTY)"
    make_event(root, name, images=0)
    assert run(str(root), "--steps", "1", "--apply", "--yes") == 0
    assert run(str(root), "--steps", "1", "--apply", "--yes") == 0
    assert [path.name for path in (july_of(root) / PARKING).iterdir()] == [name]


def test_an_empty_folder_with_no_level_above_it_is_reported_not_moved(tmp_path,
                                                                     config,
                                                                     capsys):
    """H2 has nowhere to put it, so it is left exactly where it is."""
    root = tmp_path / "loose"
    folder = root / "2026-07-15_(Wed)__00.00.00 - __TO_SPLIT__(EMPTY)"
    folder.mkdir(parents=True)
    assert run(str(root), "--force-target", "--steps", "1", "--apply",
               "--yes") == 1
    assert folder.is_dir()
    assert "no month folder or group above it" in capsys.readouterr().out


# --------------------------------------------------------------------------
# Step 3 -- launching the grouper
# --------------------------------------------------------------------------

def test_dry_run_lists_the_folders_and_opens_nothing(tmp_path, config, fake_grouper,
                                                    capsys):
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=1)")
    assert run(str(root), "--steps", "3") == 1
    assert "the grouper was not opened" in capsys.readouterr().out
    assert opened_folders(fake_grouper) == []


def test_apply_opens_every_marked_folder_one_at_a_time(tmp_path, config,
                                                       fake_grouper):
    root = make_archive(tmp_path)
    first = make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=1)")
    second = make_event(root, "2026-07-18_(Sat)__09.00.00 - __TO_SPLIT__(i=1)")
    assert run(str(root), "--steps", "3", "--apply", "--yes") == 0
    assert opened_folders(fake_grouper) == [first, second]


def test_a_folder_an_earlier_window_renamed_is_skipped(tmp_path, config,
                                                       fake_grouper, capsys):
    root = make_archive(tmp_path)
    first = make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=1)")
    second = make_event(root, "2026-07-18_(Sat)__09.00.00 - __TO_SPLIT__(i=1)")
    # What the GUI does to a day it splits: the folder is gone by the time the
    # batch reaches it.
    (root / "grouper-stand-in").mkdir()

    real_run_grouper = tool.grouper.run_grouper

    def rename_the_second(python_exe, project_path, folder):
        if folder == first:
            second.rename(second.with_name("2026-07-18_(Sat)__09.00.00 - Pier"))
        return real_run_grouper(python_exe, project_path, folder)

    tool.grouper.run_grouper = rename_the_second
    try:
        assert run(str(root), "--steps", "3", "--apply", "--yes") == 0
    finally:
        tool.grouper.run_grouper = real_run_grouper
    assert opened_folders(fake_grouper) == [first]
    assert "no longer under that name" in capsys.readouterr().out


def test_max_folders_limits_the_batch(tmp_path, config, fake_grouper, capsys):
    root = make_archive(tmp_path)
    first = make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=1)")
    make_event(root, "2026-07-18_(Sat)__09.00.00 - __TO_SPLIT__(i=1)")
    assert run(str(root), "--steps", "3", "--apply", "--yes", "--max-folders", "1") == 0
    assert opened_folders(fake_grouper) == [first]
    assert "limiting this run" in capsys.readouterr().out


def test_a_grouper_that_fails_does_not_end_the_batch(tmp_path, config,
                                                     fake_grouper, capsys):
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=1)")
    second = make_event(root, "2026-07-18_(Sat)__09.00.00 - __TO_SPLIT__(i=1)")
    Path(fake_grouper["project_path"], "main.py").write_text(
        "import sys\n"
        "open(%r, 'a', encoding='utf-8').write(sys.argv[1] + '\\n')\n"
        "sys.stderr.write('boom\\n')\n"
        "sys.exit(3)\n" % str(fake_grouper["_log"]),
        encoding="utf-8")
    assert run(str(root), "--steps", "3", "--apply", "--yes") == 1
    assert len(opened_folders(fake_grouper)) == 2
    out = capsys.readouterr().out
    assert "exited with code 3" in out
    assert "boom" in out                      # the stderr tail, not just the code
    assert str(second) in "\n".join(str(path) for path in opened_folders(fake_grouper))


def test_a_missing_grouper_stops_the_grouping_step(tmp_path, config, capsys):
    config["screenshot_grouping"] = {"python": "", "project_path": ""}
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=1)")
    assert run(str(root), "--steps", "3", "--apply", "--yes") == 2
    assert "not installed" in capsys.readouterr().out


def test_a_grouper_on_the_network_is_refused(tmp_path, config, fake_grouper,
                                             monkeypatch, capsys):
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=1)")
    project = Path(fake_grouper["project_path"])
    monkeypatch.setattr(tool.canonicalise, "drive_is_network",
                        lambda path: Path(path) == project)
    assert run(str(root), "--steps", "3", "--apply", "--yes") == 2
    assert "network location" in capsys.readouterr().out


def test_allow_network_tool_overrides_that(tmp_path, config, fake_grouper,
                                           monkeypatch):
    root = make_archive(tmp_path)
    folder = make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=1)")
    project = Path(fake_grouper["project_path"])
    monkeypatch.setattr(tool.canonicalise, "drive_is_network",
                        lambda path: Path(path) == project)
    assert run(str(root), "--steps", "3", "--apply", "--yes",
               "--allow-network-tool") == 0
    assert opened_folders(fake_grouper) == [folder]


def test_nothing_to_group_is_success(tmp_path, config, fake_grouper):
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed)__08.14.02 - Sopot weekend")
    assert run(str(root), "--steps", "3", "--apply", "--yes") == 0
    assert opened_folders(fake_grouper) == []


# --------------------------------------------------------------------------
# Step 3 -- the count around each window (T9)
# --------------------------------------------------------------------------
#
# The grouper is a separate project and obeys neither T1 nor T2. Handed two
# files captured in the same second it has renamed both onto one name and lost
# the one underneath, silently. These are the tests that say the tool notices.


def grouper_that(action):
    """Run ``action(folder)`` in place of the window, then launch for real.

    The real launcher still runs, so the argument vector, the working
    directory and the exit code are all exercised exactly as they are in the
    tests around these -- ``action`` only stands in for what a window does to
    the disk while it is open.
    """
    real = tool.grouper.run_grouper

    def stand_in(python_exe, project_path, folder):
        action(folder)
        return real(python_exe, project_path, folder)

    return real, stand_in


def journal_records(path):
    return [json.loads(line) for line in
            path.read_text(encoding="utf-8").splitlines()]


def test_a_window_that_loses_a_file_stops_the_run(tmp_path, config,
                                                  fake_grouper, capsys):
    """The same-second overwrite, in the shape it reaches this tool in."""
    root = make_archive(tmp_path)
    first = make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=2)",
                       images=2)
    second = make_event(root, "2026-07-18_(Sat)__09.00.00 - __TO_SPLIT__(i=1)")
    doomed = sorted(first.glob("*.jpg"))[1]

    real, stand_in = grouper_that(
        lambda folder: doomed.unlink() if folder == first else None)
    tool.grouper.run_grouper = stand_in
    try:
        assert run(str(root), "--steps", "3", "--apply", "--yes") == 2
    finally:
        tool.grouper.run_grouper = real

    out = capsys.readouterr().out
    assert "FILES WENT MISSING" in out
    assert "1 file(s) went missing" in out
    assert "1 image(s)/video(s) went missing" in out
    assert doomed.name in out                 # named, not just counted
    # The batch stopped where it noticed: the next folder was never opened.
    assert opened_folders(fake_grouper) == [first]
    assert second.is_dir()


def test_the_run_stops_before_any_later_step(tmp_path, config, fake_grouper,
                                             capsys):
    """Steps 4-8 rewrite names, and the names are the last record."""
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=2)", images=2)

    # A whole run, so step 1 has already renamed everything by the time the
    # window opens -- the file to destroy is found inside the folder the
    # grouper is handed, exactly as the real one would find it.
    real, stand_in = grouper_that(
        lambda target: sorted(target.glob("*.jpg"))[1].unlink())
    tool.grouper.run_grouper = stand_in
    try:
        assert run(str(root), "--apply", "--yes") == 2
    finally:
        tool.grouper.run_grouper = real

    out = capsys.readouterr().out
    assert "Step 3 could not run; stopping here." in out
    assert "STEP 4" not in out
    assert "STEP 5" not in out
    assert tool.FILES_LOST in out             # in the end-of-run issue block
    # And in the closing box, which is what is still on the screen at the end.
    # "3 issue(s) to address" is the verdict a naming problem gets; this is not
    # one of those.
    assert "Recover them before anything touches this tree." in out


def test_a_normal_split_is_not_a_loss(tmp_path, config, fake_grouper, capsys):
    """Moving a day's files down into sub-events is the whole point."""
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=3)", images=3)

    def split(target):
        sub = target / "2026-07-15_(Wed)__08.14.02 - Pier"
        sub.mkdir()
        for path in sorted(target.glob("*.jpg"))[1:]:
            path.rename(sub / path.name)

    real, stand_in = grouper_that(split)
    tool.grouper.run_grouper = stand_in
    try:
        assert run(str(root), "--steps", "3", "--apply", "--yes") == 0
    finally:
        tool.grouper.run_grouper = real
    assert "FILES WENT MISSING" not in capsys.readouterr().out


def test_a_window_that_consumes_its_own_folder_is_not_a_loss(tmp_path, config,
                                                             fake_grouper,
                                                             capsys):
    """Splitting a day may take the folder away; the count is over its parent."""
    root = make_archive(tmp_path)
    folder = make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=2)",
                        images=2)

    def split_away(target):
        for index, path in enumerate(sorted(target.glob("*.jpg"))):
            sub = target.parent / ("2026-07-15_(Wed)__08.14.0%d - Part %d"
                                   % (index, index))
            sub.mkdir()
            path.rename(sub / path.name)
        target.rmdir()

    real, stand_in = grouper_that(split_away)
    tool.grouper.run_grouper = stand_in
    try:
        assert run(str(root), "--steps", "3", "--apply", "--yes") == 0
    finally:
        tool.grouper.run_grouper = real
    assert "FILES WENT MISSING" not in capsys.readouterr().out
    assert not folder.exists()


def test_a_window_that_adds_a_file_is_not_a_loss(tmp_path, config,
                                                 fake_grouper, capsys):
    """A grouper writing a state file of its own has taken nothing away."""
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=1)")

    real, stand_in = grouper_that(
        lambda target: (target / "grouper-state.json").write_text("{}",
                                                                 encoding="utf-8"))
    tool.grouper.run_grouper = stand_in
    try:
        assert run(str(root), "--steps", "3", "--apply", "--yes") == 0
    finally:
        tool.grouper.run_grouper = real
    assert "FILES WENT MISSING" not in capsys.readouterr().out


def test_a_file_lost_from_a_sibling_folder_is_still_caught(tmp_path, config,
                                                           fake_grouper):
    """The count is over the parent, so it sees the whole month, not one day."""
    root = make_archive(tmp_path)
    first = make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=1)")
    neighbour = make_event(root, "2026-07-20_(Mon)__10.00.00 - Sopot weekend")
    doomed = next(neighbour.glob("*.jpg"))

    real, stand_in = grouper_that(lambda _folder: doomed.unlink())
    tool.grouper.run_grouper = stand_in
    try:
        assert run(str(root), "--steps", "3", "--apply", "--yes") == 2
    finally:
        tool.grouper.run_grouper = real


def test_a_crash_that_also_lost_a_file_reports_the_loss(tmp_path, config,
                                                        fake_grouper, capsys):
    """A window that died after destroying a file has still destroyed it."""
    root = make_archive(tmp_path)
    folder = make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=2)",
                        images=2)
    doomed = sorted(folder.glob("*.jpg"))[1]
    Path(fake_grouper["project_path"], "main.py").write_text(
        "import sys\n"
        "open(%r, 'a', encoding='utf-8').write(sys.argv[1] + '\\n')\n"
        "sys.exit(3)\n" % str(fake_grouper["_log"]),
        encoding="utf-8")

    real, stand_in = grouper_that(lambda _folder: doomed.unlink())
    tool.grouper.run_grouper = stand_in
    try:
        assert run(str(root), "--steps", "3", "--apply", "--yes") == 2
    finally:
        tool.grouper.run_grouper = real
    assert "FILES WENT MISSING" in capsys.readouterr().out


def test_a_lost_sidecar_stops_the_run_like_a_lost_shot(tmp_path, config,
                                                       fake_grouper, capsys):
    """X6/X3: a companion is not a lesser file, and is not counted as one."""
    root = make_archive(tmp_path)
    folder = make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=1)")
    sidecar = folder / "2026-07-15_(Wed)_08.14.00__f1.7.jpg._exif"
    sidecar.write_bytes(b"what the camera said")

    real, stand_in = grouper_that(
        lambda target: next(target.glob("*._exif")).unlink())
    tool.grouper.run_grouper = stand_in
    try:
        assert run(str(root), "--steps", "3", "--apply", "--yes") == 2
    finally:
        tool.grouper.run_grouper = real

    out = capsys.readouterr().out
    assert "1 sidecar(s)/companion(s) went missing: 1 before, 0 after" in out
    assert sidecar.name in out


def test_a_file_overwritten_in_place_stops_the_run(tmp_path, config,
                                                   fake_grouper, capsys):
    """Every count stays level; only the byte total says the file is gone."""
    root = make_archive(tmp_path)
    folder = make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=2)",
                        images=2)
    for index, path in enumerate(sorted(folder.glob("*.jpg"))):
        path.write_bytes(b"a whole shot" * (index + 50))

    # What a same-second collision looks like when the loser is truncated
    # rather than unlinked: one name, one file, a fraction of the bytes.
    real, stand_in = grouper_that(
        lambda target: sorted(target.glob("*.jpg"))[1].write_bytes(b"stub"))
    tool.grouper.run_grouper = stand_in
    try:
        assert run(str(root), "--steps", "3", "--apply", "--yes") == 2
    finally:
        tool.grouper.run_grouper = real

    out = capsys.readouterr().out
    assert "byte(s) of content went missing" in out
    # Nothing else would have caught it: the file count never moved.
    assert "file(s) went missing" not in out


def test_each_window_is_journalled_with_a_count_both_sides(tmp_path, config,
                                                           fake_grouper):
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=2)", images=2)
    journal = tmp_path / "journal.jsonl"
    assert run(str(root), "--steps", "3", "--apply", "--yes",
               "--journal", str(journal)) == 0

    records = journal_records(journal)
    opened = [record for record in records if record["event"] == "group_opened"]
    closed = [record for record in records if record["event"] == "group_closed"]
    assert len(opened) == 1 and len(closed) == 1
    # The month folder, not the day: the day may not survive its own window.
    assert opened[0]["scope"].endswith("07. July")
    assert opened[0]["before"]["files"] == 2
    assert opened[0]["before"]["media"] == 2
    assert opened[0]["before"]["sidecars"] == 0
    assert opened[0]["before"]["bytes"] == 2
    assert closed[0]["before"] == opened[0]["before"]
    assert closed[0]["after"] == opened[0]["before"]


def test_a_loss_is_journalled_with_the_names_that_went(tmp_path, config,
                                                       fake_grouper):
    root = make_archive(tmp_path)
    folder = make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=2)",
                        images=2)
    doomed = sorted(folder.glob("*.jpg"))[1]
    journal = tmp_path / "journal.jsonl"

    real, stand_in = grouper_that(lambda _folder: doomed.unlink())
    tool.grouper.run_grouper = stand_in
    try:
        assert run(str(root), "--steps", "3", "--apply", "--yes",
                   "--journal", str(journal)) == 2
    finally:
        tool.grouper.run_grouper = real

    lost = [record for record in journal_records(journal)
            if record["event"] == "group_lost_files"]
    assert len(lost) == 1
    assert lost[0]["before"]["files"] == 2
    assert lost[0]["after"]["files"] == 1
    assert [entry["name"] for entry in lost[0]["vanished"]] == [doomed.name]


def test_a_dry_run_takes_no_census_and_opens_nothing(tmp_path, config,
                                                     fake_grouper, capsys):
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=1)")
    assert run(str(root), "--steps", "3") == 1
    out = capsys.readouterr().out
    assert "the grouper was not opened" in out
    assert "FILES WENT MISSING" not in out


# --------------------------------------------------------------------------
# The census itself
# --------------------------------------------------------------------------

def census(files=0, media=0, sidecars=0, bytes=0, sizes=(), unreadable=()):
    """A Census by keyword, so a new total does not rewrite every case."""
    return tool.grouper.Census(files=files, media=media, sidecars=sidecars,
                               bytes=bytes, sizes=tuple(sizes),
                               unreadable=tuple(unreadable))


def test_the_census_counts_the_whole_subtree(tmp_path):
    root = tmp_path / "month"
    (root / "day" / "__RAW").mkdir(parents=True)
    (root / "day" / "a.jpg").write_bytes(b"12345")
    (root / "day" / "__RAW" / "a.cr2").write_bytes(b"1234567890")
    counted = tool.grouper.folder_census(root, paths=tool.canonicalise)
    assert counted.files == 2
    assert counted.bytes == 15
    assert counted.unreadable == ()


def test_the_census_tells_media_from_sidecars(tmp_path, config):
    """X6: an "._exif", a ".THM.jpg" and an ".OCR.txt" are all sidecars."""
    config["extensions"]["previews"] = [".THM.jpg", ".lrv"]
    config["extensions"]["ocr"] = [".OCR.txt"]
    root = tmp_path / "month"
    root.mkdir()
    for name in ("a.jpg", "b.mp4", "c.cr2"):
        (root / name).write_bytes(b"x")
    for name in ("a.jpg._exif", "b.mp4.THM.jpg", "b.mp4.lrv", "a.jpg.OCR.txt"):
        (root / name).write_bytes(b"xx")
    (root / "notes.txt").write_bytes(b"xxx")

    run_object = make_run(tmp_path, config)
    counted = tool.grouper.folder_census(
        root, tool.census_classifier(run_object), paths=tool.canonicalise)
    assert counted.files == 8
    assert counted.media == 3                 # the RAW is media; the preview is not
    assert counted.sidecars == 4              # ._exif, .THM.jpg, .lrv, .OCR.txt
    assert counted.bytes == 3 + 8 + 3


def test_the_count_is_over_the_parent_and_never_outside_the_target(tmp_path,
                                                                  config):
    root = make_archive(tmp_path)
    folder = make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=1)")
    run_object = make_run(root, config)
    window = tool.WindowCensus(run_object)

    # An event folder: the month above it is inside the target, so that is
    # what the two counts are taken over.
    assert window.scope_for(folder) == folder.parent

    # A tree root has no parent this run is allowed to read, so it counts
    # itself rather than reaching out of the target.
    tree = run_object.trees[0]
    assert window.scope_for(tree) == tree


def test_only_a_drop_is_a_loss():
    same = census(files=3, media=2, sidecars=1, bytes=30)
    more = census(files=4, media=3, sidecars=2, bytes=40)
    assert tool.grouper.census_loss(same, same) == []
    assert tool.grouper.census_loss(same, more) == []
    fewer = census(files=2, media=1, sidecars=0, bytes=20)
    assert len(tool.grouper.census_loss(same, fewer)) == 4


def test_each_total_alarms_on_its_own():
    """None of the four subsumes another, so each is checked separately."""
    before = census(files=3, media=2, sidecars=1, bytes=300)

    # A sidecar lost while a state file arrives: the file count never moves.
    swapped = census(files=3, media=2, sidecars=0, bytes=300)
    assert [text.split(" ")[1] for text in
            tool.grouper.census_loss(before, swapped)] == ["sidecar(s)/companion(s)"]

    # A file overwritten in place: every count is level and only the size moved.
    truncated = census(files=3, media=2, sidecars=1, bytes=180)
    losses = tool.grouper.census_loss(before, truncated)
    assert len(losses) == 1
    assert "120 byte(s) of content went missing" in losses[0]

    # A shot lost while a sidecar arrives.
    shuffled = census(files=3, media=1, sidecars=2, bytes=300)
    assert len(tool.grouper.census_loss(before, shuffled)) == 1


def test_a_rename_is_not_a_vanishing():
    before = census(files=2, media=2, bytes=30,
                    sizes=((10, "IMG_1.jpg"), (20, "IMG_2.jpg")))
    after = census(files=2, media=2, bytes=30,
                   sizes=((10, "2026-07-15.jpg"), (20, "2026-07-16.jpg")))
    assert tool.grouper.census_loss(before, after) == []
    assert tool.grouper.census_vanished(before, after) == []


def test_what_vanished_is_named_by_the_size_that_did_not_come_back():
    before = census(files=3, media=3, bytes=60,
                    sizes=((10, "a.jpg"), (20, "b.jpg"), (30, "c.jpg")))
    after = census(files=2, media=2, bytes=40,
                   sizes=((10, "renamed.jpg"), (30, "also-renamed.jpg")))
    assert tool.grouper.census_vanished(before, after) == [(20, "b.jpg")]


# --------------------------------------------------------------------------
# Confirmation
# --------------------------------------------------------------------------

def test_applying_with_no_terminal_and_no_yes_is_refused(tmp_path, config,
                                                         fake_grouper, capsys):
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=1)")
    # pytest captures stdin, so isatty() is already False: this is the
    # unattended case, and without --yes it must not proceed.
    assert run(str(root), "--steps", "3", "--apply") == 2
    assert "No terminal to confirm at" in capsys.readouterr().out
    assert opened_folders(fake_grouper) == []


def test_a_network_target_is_confirmed_before_anything_is_applied(
        tmp_path, config, monkeypatch, capsys):
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed) - 1. ######")
    monkeypatch.setattr(tool.canonicalise, "drive_is_network", lambda path: True)
    monkeypatch.setattr(tool.canonicalise, "resolve_target",
                        lambda target, keep, report: target)
    assert run(str(root), "--steps", "1", "--apply") == 2
    assert "Not confirmed" in capsys.readouterr().out
    # The legacy placeholder is still there: step 1 never ran.
    assert (root / "2026" / "07. July" / "2026-07-15_(Wed) - 1. ######").is_dir()


def test_only_the_confirmation_word_is_a_yes(tmp_path, config, monkeypatch):
    root = make_archive(tmp_path)
    run_object = make_run(root, config)
    monkeypatch.setattr(tool.sys, "stdin", type("Tty", (), {"isatty": lambda self: True})())
    monkeypatch.setattr("builtins.input", lambda prompt: "y")
    assert run_object.confirm("really?") is False
    monkeypatch.setattr("builtins.input", lambda prompt: "  APPLY  ")
    assert run_object.confirm("really?") is True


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
# A dry run does not call the same tool twice
# --------------------------------------------------------------------------

def test_a_dry_run_skips_the_repeat_passes(tmp_path, config, capsys):
    """Nothing changed between them, so the second would repeat the first."""
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed) - 1. ######")

    assert run(str(root)) == 1

    out = capsys.readouterr().out
    assert "STEP 4" in out and "STEP 5" in out
    assert out.count("skipped, a dry run leaves nothing") == 2
    assert "step 2 already reported it" in out
    assert "step 1 already reported it" in out


def test_an_applied_run_still_makes_both_passes(tmp_path, config, fake_grouper,
                                                capsys):
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed) - 1. ######")

    assert run(str(root), "--apply", "--yes") == 0

    out = capsys.readouterr().out
    assert "skipped, a dry run leaves nothing" not in out
    assert "Canonicalising (again)" in out
    assert "Reconciling (again)" in out


def test_a_repeat_asked_for_on_its_own_still_runs(tmp_path, config, capsys):
    """--steps 5 means step 5, dry run or not: nothing came before it."""
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed) - 1. ######")

    assert run(str(root), "--steps", "5") == 1

    out = capsys.readouterr().out
    assert "Canonicalising (again)" in out
    assert "skipped, a dry run leaves nothing" not in out


# --------------------------------------------------------------------------
# Non-compliant folders, gathered and shown at the end
# --------------------------------------------------------------------------

def test_non_compliant_folders_are_reported_at_the_end(tmp_path, config, capsys):
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed)__08.14.02 - Lens tests")
    junk = root / "2026" / "07. July" / "Random Junk Folder"
    junk.mkdir()

    assert run(str(root), "--steps", "2") in (0, 1)

    out = capsys.readouterr().out
    assert "NON-COMPLIANT FOLDERS  (1)" in out
    assert str(junk) in out
    # Before the summary, and the summary last: whichever is printed last is
    # the one still on the screen when the run ends, and that is the verdict.
    assert out.index("NON-COMPLIANT FOLDERS") < out.index("SUMMARY")
    assert out.index("SUMMARY") < out.index("ISSUE(S) TO ADDRESS")


def test_nothing_to_report_prints_no_section(tmp_path, config, capsys):
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed)__08.14.02 - Lens tests")

    assert run(str(root), "--steps", "2") in (0, 1)

    assert "NON-COMPLIANT" not in capsys.readouterr().out


def test_a_legacy_container_with_no_equivalent_is_reported(tmp_path, config,
                                                           capsys):
    root = make_archive(tmp_path)
    event = make_event(root, "2026-07-15_(Wed)__08.14.02 - Lens tests")
    unsupported = event / "##   UNSUPPORTED EXTENSIONS   ##"
    unsupported.mkdir()
    (unsupported / "weird.xyz").write_bytes(b"x")

    assert run(str(root), "--steps", "2") in (0, 1)

    out = capsys.readouterr().out
    assert "NON-COMPLIANT FOLDERS" in out
    assert "no modern equivalent" in out
    assert (unsupported / "weird.xyz").is_file()


def test_legacy_containers_migrate_through_the_tool(tmp_path, config):
    root = make_archive(tmp_path)
    event = make_event(root, "2026-07-15_(Wed)__08.14.02 - Lens tests")
    legacy = event / "##   RAWs   ##"
    legacy.mkdir()
    (legacy / "2026-07-15_(Wed)__08.14.02__RAW__f1.7.CR2").write_bytes(b"raw")

    assert run(str(root), "--steps", "2", "--apply", "--yes") == 0

    assert (event / "__RAW" / "2026-07-15_(Wed)__08.14.02__RAW__f1.7.CR2").is_file()
    assert not legacy.exists()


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


# --------------------------------------------------------------------------
# Month-level parking (ARCHIVE_STANDARD.md H1-H6)
# --------------------------------------------------------------------------

def test_nested_parking_is_hoisted_to_the_month_and_its_shell_removed(
        tmp_path, config):
    root = make_archive(tmp_path)
    event = make_event(
        root, "2026-07-15_(Wed)__08.14.02___GROUP___[ Sopot ]___2026-07-15_(Wed)__08.14.02_(n=1)",
        images=0)
    nested = event / "__EMPTY_SUBFOLDERS"
    parked = nested / "2026-07-15_(Wed)__09.00.00 - __TO_SPLIT__(EMPTY)"
    parked.mkdir(parents=True)

    assert run(str(root), "--steps", "2", "--apply", "--yes") == 0

    month_parking = event.parent / "__EMPTY_SUBFOLDERS"
    assert (month_parking / parked.name).is_dir()
    assert not nested.exists()


def test_parking_hoist_is_recursive_and_flattens_every_area_into_the_month(
        tmp_path, config):
    root = make_archive(tmp_path)
    event = make_event(root, "2026-07-15_(Wed)__08.14.02 - Group", images=0)
    outer = event / "__EMPTY_SUBFOLDERS"
    parked_day = outer / "2026-07-15_(Wed)__09.00.00 - old empty day"
    inner = parked_day / "__EMPTY_SUBFOLDERS"
    deepest = inner / "2026-07-15_(Wed)__10.00.00 - old empty sub-event"
    deepest.mkdir(parents=True)

    assert run(str(root), "--steps", "2", "--apply", "--yes") == 0

    month_parking = event.parent / "__EMPTY_SUBFOLDERS"
    assert (month_parking / parked_day.name).is_dir()
    assert (month_parking / deepest.name).is_dir()
    assert not outer.exists()
    assert not (month_parking / parked_day.name / "__EMPTY_SUBFOLDERS").exists()


def test_parking_hoist_versions_a_name_collision_instead_of_overwriting(
        tmp_path, config):
    root = make_archive(tmp_path)
    event = make_event(root, "2026-07-15_(Wed)__08.14.02 - Group", images=0)
    name = "2026-07-15_(Wed)__09.00.00 - __TO_SPLIT__(EMPTY)"
    existing = event.parent / "__EMPTY_SUBFOLDERS" / name
    incoming = event / "__EMPTY_SUBFOLDERS" / name
    existing.mkdir(parents=True)
    incoming.mkdir(parents=True)
    (existing / "keep.txt").write_text("existing", encoding="utf-8")

    assert run(str(root), "--steps", "2", "--apply", "--yes") == 0

    month_parking = event.parent / "__EMPTY_SUBFOLDERS"
    assert (month_parking / name / "keep.txt").read_text(encoding="utf-8") == "existing"
    assert (month_parking / f"{name}_2").is_dir()


def test_parking_hoist_dry_run_reports_but_changes_nothing(tmp_path, config, capsys):
    root = make_archive(tmp_path)
    event = make_event(root, "2026-07-15_(Wed)__08.14.02 - Group", images=0)
    nested = event / "__EMPTY_SUBFOLDERS"
    parked = nested / "2026-07-15_(Wed)__09.00.00 - __TO_SPLIT__(EMPTY)"
    parked.mkdir(parents=True)

    assert run(str(root), "--steps", "2") == 1

    assert parked.is_dir()
    assert not (event.parent / "__EMPTY_SUBFOLDERS").exists()
    out = capsys.readouterr().out
    assert "Nested parking areas" in out
    assert "empty parking shell" in out


def test_parked_dated_folders_never_reenter_the_grouper(tmp_path, config):
    root = make_archive(tmp_path)
    parked = (root / "2026" / "07. July" / "__EMPTY_SUBFOLDERS" /
              "2026-07-15_(Wed)__09.00.00 - __TO_SPLIT__(i=1)")
    parked.mkdir(parents=True)
    (parked / "2026-07-15_(Wed)__09.00.00__f1.7.jpg").write_bytes(b"x")

    run_state = tool.Run(
        type("Args", (), {
            "apply": False, "quiet": False, "yes": True,
            "allow_network_tool": False, "max_folders": 0,
            "open_all": False,
        })(),
        root, [root / "2026"], False)

    assert tool.find_to_split_folders(run_state) == []


# --------------------------------------------------------------------------
# Steps, ordering and exit codes
# --------------------------------------------------------------------------

def test_steps_run_in_their_fixed_order_however_they_are_typed():
    assert tool.selected_steps("3,1") == [1, 3]
    assert tool.selected_steps(None) == [0, 1, 2, 3, 4, 5, 6, 7, 8]
    assert tool.selected_steps("2") == [2]


def test_a_bad_step_number_is_an_error(tmp_path, config, capsys):
    root = make_archive(tmp_path)
    assert run(str(root), "--steps", "99") == 2
    assert "Bad --steps" in capsys.readouterr().out


def test_step_one_canonicalises_and_step_three_runs_again(tmp_path, config,
                                                          fake_grouper):
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed) - 1. ######")
    assert run(str(root), "--steps", "1,3", "--apply", "--yes") == 0
    july = root / "2026" / "07. July"
    names = sorted(path.name for path in july.iterdir() if path.is_dir())
    assert names == ["2026-07-15_(Wed)__08.14.00 - __TO_SPLIT__(i=1_e=0)"]


def test_the_whole_run_end_to_end(tmp_path, config, fake_grouper, capsys):
    """1 renames the placeholder, 2 opens what 1 marked, 3 tidies after it."""
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed) - 1. ######")
    assert run(str(root), "--apply", "--yes") == 0
    assert [path.name for path in opened_folders(fake_grouper)] == [
        "2026-07-15_(Wed)__08.14.00 - __TO_SPLIT__(i=1_e=0)"]
    out = capsys.readouterr().out
    assert "NOT IMPLEMENTED" not in out
    assert "Archive standard: 0 outstanding" in out
    assert "SUMMARY" in out
    assert "ALL CLEAR" in out


def test_a_dry_run_changes_nothing(tmp_path, config, fake_grouper):
    root = make_archive(tmp_path)
    folder = make_event(root, "2026-07-15_(Wed) - 1. ######")
    before = sorted(str(path) for path in root.rglob("*"))
    assert run(str(root)) == 1
    assert sorted(str(path) for path in root.rglob("*")) == before
    assert folder.is_dir()
    assert opened_folders(fake_grouper) == []


# --------------------------------------------------------------------------
# Journal
# --------------------------------------------------------------------------

def test_an_applied_run_journals_what_it_did(tmp_path, config, fake_grouper):
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=1)")
    journal = tmp_path / "journal.jsonl"
    assert run(str(root), "--apply", "--yes", "--journal", str(journal)) == 0
    records = [json.loads(line) for line in
               journal.read_text(encoding="utf-8").splitlines()]
    events = [record["event"] for record in records]
    assert events[0] == "run_started"
    assert events[-1] == "run_finished"
    assert "group_opened" in events and "group_closed" in events
    assert all("at" in record for record in records)


def test_a_dry_run_writes_no_journal(tmp_path, config):
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=1)")
    assert run(str(root)) == 1
    assert list(root.rglob("_restructure_journal_*.jsonl")) == []


def test_an_unwritable_journal_does_not_end_the_run(tmp_path, config, fake_grouper):
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=1)")
    unwritable = tmp_path / "no such folder" / "journal.jsonl"
    assert run(str(root), "--apply", "--yes", "--journal", str(unwritable)) == 0
    assert opened_folders(fake_grouper) != []


# --------------------------------------------------------------------------
# Step 6 -- mark and time the groups (ARCHIVE_STANDARD.md section 3)
# --------------------------------------------------------------------------

def make_group(root, name, children, year="2026", month="07. July"):
    """A dated parent folder holding dated children, each with stamped shots.

    ``children`` maps a child folder name to the stamps its files carry, so a
    test states exactly what the span it expects should be computed from.
    """
    parent = root / year / month / name
    parent.mkdir(parents=True, exist_ok=True)
    for child_name, file_stamps in children.items():
        child = parent / child_name
        child.mkdir(parents=True, exist_ok=True)
        for stamp in file_stamps:
            (child / ("%s__f1.7__SG23U.jpg" % stamp)).write_bytes(b"x")
    return parent


def month_entries(folder):
    """What the month folder holds, so a rename can be read off it."""
    return sorted(path.name for path in folder.parent.iterdir())


def test_a_parent_of_dated_folders_is_marked_timed_and_spanned(tmp_path, config):
    """C1, C5, C6: the marker, the start off the earliest file, the end off the last."""
    root = make_archive(tmp_path)
    group = make_group(root, "2026-07-15_(Wed) - Sopot weekend", {
        "2026-07-15_(Wed)__08.14.02": ["2026-07-15_(Wed)__08.14.02"],
        "2026-07-16_(Thu)__09.10.44": ["2026-07-16_(Thu)__19.02.44"],
    })
    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    assert month_entries(group) == [
        "2026-07-15_(Wed)__08.14.02___GROUP___[ Sopot weekend ]"
        "___2026-07-16_(Thu)__19.02.44_(n=2)"]


def test_a_single_day_group_still_states_both_ends(tmp_path, config):
    """C9: a day split into sub-events is the same shape as a fortnight."""
    root = make_archive(tmp_path)
    group = make_group(root, "2026-07-18_(Sat) - pier", {
        "2026-07-18_(Sat)__11.03.27": ["2026-07-18_(Sat)__11.03.27"],
        "2026-07-18_(Sat)__14.31.09": ["2026-07-18_(Sat)__22.14.09"],
    })
    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    assert month_entries(group) == [
        "2026-07-18_(Sat)__11.03.27___GROUP___[ pier ]___2026-07-18_(Sat)__22.14.09_(n=2)"]


def test_a_leaf_folder_is_left_alone(tmp_path, config):
    root = make_archive(tmp_path)
    folder = make_event(root, "2026-07-15_(Wed)__08.14.02 - Lens tests")
    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    assert month_entries(folder) == ["2026-07-15_(Wed)__08.14.02 - Lens tests"]


def test_a_dry_run_changes_nothing_and_reports_pending(tmp_path, config, capsys):
    root = make_archive(tmp_path)
    group = make_group(root, "2026-07-15_(Wed) - Sopot weekend", {
        "2026-07-15_(Wed)__08.14.02": ["2026-07-15_(Wed)__08.14.02"],
    })
    assert run(str(root), "--steps", "6") == 1
    assert month_entries(group) == ["2026-07-15_(Wed) - Sopot weekend"]
    assert "Nothing was changed" in capsys.readouterr().out


def test_the_legacy_marker_is_converted_and_the_description_kept(tmp_path, config):
    """C15: the pre-v0.9 spelling is read once and written back as the new one."""
    root = make_archive(tmp_path)
    group = make_group(
        root, "2026-07-15_(Wed)__08.14.02#16 - __CONTAINER__(d=1) - Malbork trip", {
            "2026-07-15_(Wed)__08.14.02": ["2026-07-15_(Wed)__08.14.02"],
            "2026-07-16_(Thu)__09.10.44": ["2026-07-16_(Thu)__17.40.11"],
        })
    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    assert month_entries(group) == [
        "2026-07-15_(Wed)__08.14.02___GROUP___[ Malbork trip ]"
        "___2026-07-16_(Thu)__17.40.11_(n=2)"]


def test_a_stale_count_and_a_stale_span_are_both_rebuilt(tmp_path, config):
    """C11: the stamps belong to the tool, and it corrects them where they lie."""
    root = make_archive(tmp_path)
    group = make_group(
        root, "2026-07-15_(Wed)__08.14.02#20__23.59.59 - ____GROUP____(d=9) - Sopot", {
            "2026-07-15_(Wed)__08.14.02": ["2026-07-15_(Wed)__08.14.02"],
            "2026-07-16_(Thu)__09.10.44": ["2026-07-16_(Thu)__19.02.44"],
        })
    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    assert month_entries(group) == [
        "2026-07-15_(Wed)__08.14.02___GROUP___[ Sopot ]"
        "___2026-07-16_(Thu)__19.02.44_(n=2)"]


def test_a_name_in_the_v1_2_spelling_is_rewritten_without_the_spaces(
        tmp_path, config):
    """C15b: " __GROUP[ ... ] ___<end>" is read, and written back joined."""
    root = make_archive(tmp_path)
    group = make_group(
        root, "2026-07-15_(Wed)__08.14.02 __GROUP[ Sopot ]"
              " ___2026-07-16_(Thu)__19.02.44_(n=2)", {
            "2026-07-15_(Wed)__08.14.02": ["2026-07-15_(Wed)__08.14.02"],
            "2026-07-16_(Thu)__09.10.44": ["2026-07-16_(Thu)__19.02.44"],
        })
    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    assert month_entries(group) == [
        "2026-07-15_(Wed)__08.14.02___GROUP___[ Sopot ]"
        "___2026-07-16_(Thu)__19.02.44_(n=2)"]


def test_a_folder_that_lost_its_children_loses_the_marker_and_the_span(
        tmp_path, config):
    """C2: adding or removing the last dated child flips the marker."""
    root = make_archive(tmp_path)
    group = make_group(
        root, "2026-07-15_(Wed)__08.14.02#16__19.02.44 - ____GROUP____(d=2) - Sopot",
        {})
    (group / "2026-07-15_(Wed)__08.14.02__f1.7__SG23U.jpg").write_bytes(b"x")
    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    assert month_entries(group) == ["2026-07-15_(Wed)__08.14.02 - Sopot"]


def test_a_nested_group_spans_everything_beneath_it(tmp_path, config):
    """C6 over a nest: the outer end comes off the inner span, not the child's date."""
    root = make_archive(tmp_path)
    outer = make_group(root, "2026-07-15_(Wed) - Norway", {
        "2026-07-15_(Wed)__08.14.02": ["2026-07-15_(Wed)__08.14.02"],
    })
    inner = outer / "2026-07-16_(Thu)__09.10.44 - the fjords"
    first = inner / "2026-07-16_(Thu)__09.10.44"
    last = inner / "2026-07-18_(Sat)__06.55.02"
    first.mkdir(parents=True)
    last.mkdir(parents=True)
    (first / "2026-07-16_(Thu)__09.10.44__f1.7__SG23U.jpg").write_bytes(b"x")
    (last / "2026-07-18_(Sat)__20.11.19__f1.7__SG23U.jpg").write_bytes(b"x")

    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    assert month_entries(outer) == [
        "2026-07-15_(Wed)__08.14.02___GROUP___[ Norway ]"
        "___2026-07-18_(Sat)__20.11.19_(n=2)"]
    renamed = outer.parent / month_entries(outer)[0]
    assert sorted(path.name for path in renamed.iterdir()) == [
        "2026-07-15_(Wed)__08.14.02",
        "2026-07-16_(Thu)__09.10.44___GROUP___[ the fjords ]"
        "___2026-07-18_(Sat)__20.11.19_(n=2)",
    ]


def test_media_inside_a_group_is_reported_and_never_moved(tmp_path, config, capsys):
    """C3 is reported; C4, which would move it down, is the fixing tool's."""
    root = make_archive(tmp_path)
    group = make_group(root, "2026-07-15_(Wed) - Sopot", {
        "2026-07-15_(Wed)__08.14.02": ["2026-07-15_(Wed)__08.14.02"],
    })
    loose = "2026-07-15_(Wed)__12.00.00__f1.7__SG23U.jpg"
    (group / loose).write_bytes(b"x")
    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    assert "C4, for the fixing tool" in capsys.readouterr().out
    renamed = group.parent / month_entries(group)[0]
    assert (renamed / loose).is_file()               # still exactly where it was


def test_a_taxonomy_subfolder_inside_a_group_is_reported(tmp_path, config, capsys):
    root = make_archive(tmp_path)
    group = make_group(root, "2026-07-15_(Wed) - Sopot", {
        "2026-07-15_(Wed)__08.14.02": ["2026-07-15_(Wed)__08.14.02"],
    })
    (group / "__RAW").mkdir()
    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    assert "__RAW" in capsys.readouterr().out


def test_a_geolocations_folder_inside_a_group_is_allowed(tmp_path, config, capsys):
    """C3a: the one taxonomy subfolder a group may hold.

    A track covering the whole trip belongs to the group, not to whichever day
    it happens to start on -- so ``__GEOLOCATIONS`` is admitted here and
    nothing else is.
    """
    root = make_archive(tmp_path)
    group = make_group(root, "2026-07-15_(Wed) - Sopot", {
        "2026-07-15_(Wed)__08.14.02": ["2026-07-15_(Wed)__08.14.02"],
    })
    tracks = group / "__GEOLOCATIONS"
    tracks.mkdir()
    (tracks / "norway.gpx").write_bytes(b"<gpx/>")
    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    out = capsys.readouterr().out
    assert "__GEOLOCATIONS" not in out
    assert "not a dated folder" not in out
    renamed = group.parent / month_entries(group)[0]
    assert (renamed / "__GEOLOCATIONS" / "norway.gpx").is_file()


def test_a_second_geolocations_folder_inside_a_group_is_reported(
        tmp_path, config, capsys):
    """C3a allows exactly one, the way C3 allows exactly one parking area."""
    root = make_archive(tmp_path)
    group = make_group(root, "2026-07-15_(Wed) - Sopot", {
        "2026-07-15_(Wed)__08.14.02": ["2026-07-15_(Wed)__08.14.02"],
    })
    (group / "__GEOLOCATIONS").mkdir()
    (group / "__geolocations_2").mkdir()
    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    assert "__geolocations_2" in capsys.readouterr().out


def test_a_parking_area_inside_a_group_is_allowed(tmp_path, config, capsys):
    """H2: a group is a level dated folders sit on, so a parking area may too.

    It holds the sub-events that group has emptied, beside the ones it still
    has -- which is the whole of the sibling rule.
    """
    root = make_archive(tmp_path)
    group = make_group(root, "2026-07-15_(Wed) - Sopot", {
        "2026-07-15_(Wed)__08.14.02": ["2026-07-15_(Wed)__08.14.02"],
    })
    parking = group / "__EMPTY_SUBFOLDERS"
    parking.mkdir()
    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    out = capsys.readouterr().out
    assert "neither a dated folder" not in out
    assert "H2/H6" not in out
    renamed = group.parent / month_entries(group)[0]
    assert (renamed / "__EMPTY_SUBFOLDERS").is_dir()      # left exactly where it was


def test_a_group_whose_earliest_file_predates_every_day_is_reported_not_moved(
        tmp_path, config, capsys):
    """N6: a file older than every day folder beneath is a stray, not a start."""
    root = make_archive(tmp_path)
    group = make_group(root, "2026-07-15_(Wed)__08.14.02 - Sopot", {
        "2026-07-15_(Wed)__08.14.02": ["2026-06-30_(Tue)__08.14.02"],
    })
    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    assert "a stray, not a start" in capsys.readouterr().out
    assert group.is_dir()                            # untouched, still where it was


def test_a_group_with_no_stamped_file_anywhere_is_reported_not_guessed_at(
        tmp_path, config, capsys):
    root = make_archive(tmp_path)
    group = make_group(root, "2026-07-15_(Wed)__08.14.02 - Sopot", {
        "2026-07-15_(Wed)__08.14.02": [],
    })
    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    assert "no file under it carries a capture stamp" in capsys.readouterr().out
    assert group.is_dir()


def test_a_split_day_with_nothing_left_at_its_top_level_becomes_a_group(
        tmp_path, config):
    """The ordinary case: the grouper split the day, so the parent is a group now.

    The counts go with the marker -- "(i=79)" is what the day held before it
    was split, not a name -- and the folder comes out carrying ``__TO_LABEL__``,
    because neither it nor its children has ever been named and a group waiting
    for a name should look like it is waiting (N11).
    """
    root = make_archive(tmp_path)
    group = make_group(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=2)", {
        "2026-07-15_(Wed)__08.14.02": ["2026-07-15_(Wed)__08.14.02"],
        "2026-07-15_(Wed)__14.31.09": ["2026-07-15_(Wed)__16.20.31"],
    })
    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    assert month_entries(group) == [
        "2026-07-15_(Wed)__08.14.02___GROUP___[ __TO_LABEL__ ]___2026-07-15_(Wed)__16.20.31_(n=2)"]


def test_a_half_split_day_keeps_its_marker_and_is_reported(tmp_path, config, capsys):
    """A day with children AND shots of its own is both things at once.

    Taking ``__TO_SPLIT__`` off would strand the loose media -- step 3 finds
    folders by that marker -- and moving it down into a child is C4, which
    the fixing tool does under a prompt. So the folder is left exactly as it
    is and reported.
    """
    root = make_archive(tmp_path)
    group = make_group(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=3)", {
        "2026-07-15_(Wed)__08.14.02": ["2026-07-15_(Wed)__08.14.02"],
    })
    (group / "2026-07-15_(Wed)__12.00.00__f1.7__SG23U.jpg").write_bytes(b"x")
    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    assert month_entries(group) == [
        "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=3)"]      # untouched
    out = capsys.readouterr().out
    assert "__TO_SPLIT__" in out and "C4, for the fixing tool" in out


def test_a_name_a_person_wrote_survives_becoming_a_group(tmp_path, config):
    """T7: the label is the same claim as a description, written before C1 existed."""
    root = make_archive(tmp_path)
    group = make_group(root, "2026-07-15_(Wed)__08.14.02 - 1. Sopot weekend", {
        "2026-07-15_(Wed)__08.14.02": ["2026-07-15_(Wed)__08.14.02"],
    })
    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    assert month_entries(group) == [
        "2026-07-15_(Wed)__08.14.02___GROUP___[ Sopot weekend ]___2026-07-15_(Wed)__08.14.02_(n=1)"]


def test_the_legacy_placeholder_is_not_mistaken_for_a_name(tmp_path, config):
    root = make_archive(tmp_path)
    group = make_group(root, "2026-07-15_(Wed)__08.14.02 - 1. ######", {
        "2026-07-15_(Wed)__08.14.02": ["2026-07-15_(Wed)__08.14.02"],
    })
    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    assert month_entries(group) == [
        "2026-07-15_(Wed)__08.14.02___GROUP___[ __TO_LABEL__ ]___2026-07-15_(Wed)__08.14.02_(n=1)"]


# --------------------------------------------------------------------------
# Naming a group nobody has named (N11)
# --------------------------------------------------------------------------

def test_a_group_takes_the_description_all_its_children_agree_on(tmp_path, config):
    """Agreement invents nothing: if every child says Sopot, the group is Sopot."""
    root = make_archive(tmp_path)
    group = make_group(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=2)", {
        "2026-07-15_(Wed)__08.14.02 - Sopot": ["2026-07-15_(Wed)__08.14.02"],
        "2026-07-15_(Wed)__14.31.09 - Sopot": ["2026-07-15_(Wed)__16.20.31"],
    })
    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    assert month_entries(group) == [
        "2026-07-15_(Wed)__08.14.02___GROUP___[ Sopot ]___2026-07-15_(Wed)__16.20.31_(n=2)"]


def test_children_that_disagree_leave_the_group_asking_for_a_name(tmp_path, config):
    root = make_archive(tmp_path)
    group = make_group(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=2)", {
        "2026-07-15_(Wed)__08.14.02 - Sopot": ["2026-07-15_(Wed)__08.14.02"],
        "2026-07-15_(Wed)__14.31.09 - the pier": ["2026-07-15_(Wed)__16.20.31"],
    })
    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    assert month_entries(group) == [
        "2026-07-15_(Wed)__08.14.02___GROUP___[ __TO_LABEL__ ]___2026-07-15_(Wed)__16.20.31_(n=2)"]


def test_one_unnamed_child_is_enough_to_withhold_the_name(tmp_path, config):
    """A group spans everything under it, so a name has to cover everything."""
    root = make_archive(tmp_path)
    group = make_group(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=2)", {
        "2026-07-15_(Wed)__08.14.02 - Sopot": ["2026-07-15_(Wed)__08.14.02"],
        "2026-07-15_(Wed)__14.31.09": ["2026-07-15_(Wed)__16.20.31"],
    })
    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    assert month_entries(group) == [
        "2026-07-15_(Wed)__08.14.02___GROUP___[ __TO_LABEL__ ]___2026-07-15_(Wed)__16.20.31_(n=2)"]


def test_to_label_is_not_sticky(tmp_path, config):
    """The marker is a question, so it is re-asked -- and answered when it can be.

    A group marked on one run and given agreeing children before the next comes
    out named. Were ``__TO_LABEL__`` read as a description, T7 would protect it
    and the one marker meant to be replaced would be the one nothing replaces.
    """
    root = make_archive(tmp_path)
    group = make_group(root, "2026-07-15_(Wed)__08.14.02 - __TO_SPLIT__(i=1)", {
        "2026-07-15_(Wed)__08.14.02 - Sopot": ["2026-07-15_(Wed)__08.14.02"],
    })
    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    named = root / "2026" / "07. July" / month_entries(group)[0]
    assert "___GROUP___[ Sopot ]" in named.name

    # A second child arrives, agreeing with the first: the name still holds.
    child = named / "2026-07-15_(Wed)__14.31.09 - Sopot"
    child.mkdir()
    (child / "2026-07-15_(Wed)__16.20.31__f1.7__SG23U.jpg").write_bytes(b"x")
    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    assert month_entries(named) == [
        "2026-07-15_(Wed)__08.14.02___GROUP___[ Sopot ]___2026-07-15_(Wed)__16.20.31_(n=2)"]


def test_a_person_replacing_the_marker_is_never_overwritten(tmp_path, config):
    """T7: once somebody types a name over the question, it is theirs."""
    root = make_archive(tmp_path)
    group = make_group(
        root,
        "2026-07-15_(Wed)__08.14.02#15__16.20.31 - ____GROUP____(d=2) - Sopot weekend",
        {
            "2026-07-15_(Wed)__08.14.02 - Sopot": ["2026-07-15_(Wed)__08.14.02"],
            "2026-07-15_(Wed)__14.31.09 - Sopot": ["2026-07-15_(Wed)__16.20.31"],
        })
    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    assert month_entries(group) == [
        "2026-07-15_(Wed)__08.14.02___GROUP___[ Sopot weekend ]___2026-07-15_(Wed)__16.20.31_(n=2)"]


def test_a_group_falling_back_to_a_leaf_drops_the_marker_and_the_question(
        tmp_path, config):
    """C2: no dated children, no marker -- and no question about a group either."""
    root = make_archive(tmp_path)
    group = make_group(
        root,
        "2026-07-15_(Wed)__08.14.02___GROUP___[ __TO_LABEL__ ]___2026-07-15_(Wed)__08.14.02_(n=1)",
        {})
    (group / "2026-07-15_(Wed)__08.14.02__f1.7__SG23U.jpg").write_bytes(b"x")
    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    assert month_entries(group) == ["2026-07-15_(Wed)__08.14.02"]


# --------------------------------------------------------------------------
# H2 -- a parking area is a sibling of what it parks, at whatever level
# --------------------------------------------------------------------------

def test_a_parking_area_inside_a_group_is_left_where_it_is(tmp_path, config):
    """H2: a group holds dated children, so it is a level a parking area sits on.

    This is the case that separates the sibling rule from a month-level one:
    hoisting here would carry a sub-event out of the group it was emptied from
    and drop it among the month's own days, where nothing says where it came
    from.
    """
    root = make_archive(tmp_path)
    group = make_group(
        root, "2026-07-15_(Wed)__08.14.02___GROUP___[ Sopot ]___2026-07-15_(Wed)__08.14.02_(n=1)", {
            "2026-07-15_(Wed)__08.14.02": ["2026-07-15_(Wed)__08.14.02"],
        })
    parked = group / "__EMPTY_SUBFOLDERS" / "2026-07-16_(Thu)__00.00.00 - __TO_SPLIT__(EMPTY)"
    parked.mkdir(parents=True)

    assert run(str(root), "--steps", "2", "--apply", "--yes") == 0

    assert parked.is_dir()                                   # untouched
    assert not (group.parent / "__EMPTY_SUBFOLDERS").exists()  # nothing at month level


def test_a_parking_area_inside_a_leaf_day_is_hoisted_one_level(tmp_path, config):
    """H6: a leaf dated folder holds one event's files, and a parked folder is not one.

    The legacy-container migration used to put a shell here. It belongs beside
    the day, not inside it.
    """
    root = make_archive(tmp_path)
    day = make_event(root, "2026-07-15_(Wed)__08.14.02 - Lens tests", images=1)
    nested = day / "__EMPTY_SUBFOLDERS"
    (nested / "##   EXIFs   ##").mkdir(parents=True)

    assert run(str(root), "--steps", "2", "--apply", "--yes") == 0

    assert not nested.exists()
    assert (day.parent / "__EMPTY_SUBFOLDERS" / "##   EXIFs   ##").is_dir()


def test_a_parking_area_inside_a_leaf_day_inside_a_group_stops_at_the_group(
        tmp_path, config):
    """The two rules together: hoist out of the leaf, but no further than the group."""
    root = make_archive(tmp_path)
    group = make_group(
        root, "2026-07-15_(Wed)__08.14.02___GROUP___[ Sopot ]___2026-07-15_(Wed)__08.14.02_(n=1)", {
            "2026-07-15_(Wed)__08.14.02": ["2026-07-15_(Wed)__08.14.02"],
        })
    day = group / "2026-07-15_(Wed)__08.14.02"
    nested = day / "__EMPTY_SUBFOLDERS"
    (nested / "##   EXIFs   ##").mkdir(parents=True)

    assert run(str(root), "--steps", "2", "--apply", "--yes") == 0

    assert not nested.exists()
    assert (group / "__EMPTY_SUBFOLDERS" / "##   EXIFs   ##").is_dir()
    assert not (group.parent / "__EMPTY_SUBFOLDERS").exists()


def test_a_parking_area_above_its_level_is_left_alone(tmp_path, config):
    """H7: one under a year folder is reported, never pushed down into a month.

    Which month each folder in it belongs to is a different question, and
    hoisting is not the pass that answers it.
    """
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed)__08.14.02 - Lens tests")
    year_parking = root / "2026" / "__EMPTY_SUBFOLDERS"
    parked = year_parking / "2026-07-19_(Sun)__00.00.00 - __TO_SPLIT__(EMPTY)"
    parked.mkdir(parents=True)

    assert run(str(root), "--steps", "2", "--apply", "--yes") == 0

    assert parked.is_dir()


# --------------------------------------------------------------------------
# The framed verdicts: after each step, and at the very end
# --------------------------------------------------------------------------
#
# These assert on what is on the screen, because that is the whole of what
# they are for. A finding somebody has to scroll back to has not been
# reported.

FRAME_EDGES = ("\u250c", "\u2514", "\u2502", "\u2554", "\u255a", "\u2551",
               "+", "|")


def framed(out):
    """The lines that are part of a frame, in either character set."""
    return [row for row in out.splitlines()
            if row.lstrip()[:1] in FRAME_EDGES]


def test_every_frame_stands_two_columns_in_from_the_edge(tmp_path, config,
                                                         capsys):
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed)__08.14.02 - Lens tests")
    (root / "2026" / "07. July" / "Random Junk Folder").mkdir()

    run(str(root), "--steps", "2")

    rows = framed(capsys.readouterr().out)
    assert rows                                   # headers, verdicts, banner
    assert all(row.startswith(tool.FRAME_MARGIN + row.lstrip()[0])
               for row in rows)


def test_a_frame_and_its_margin_fit_the_terminal(monkeypatch):
    monkeypatch.setenv("COLUMNS", "70")
    monkeypatch.setenv("LINES", "24")
    assert tool.frame_width() + len(tool.FRAME_MARGIN) <= 70


# --------------------------------------------------------------------------
# Whose voice a line is in
# --------------------------------------------------------------------------

def test_this_tool_tags_what_it_says_itself(tmp_path, config, capsys):
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed)__08.14.02 - Lens tests")

    run(str(root), "--steps", "2")

    out = capsys.readouterr().out
    assert "%s Reconciling" % tool.SPEAKER_TAG in out


def test_what_it_relays_from_another_tool_is_not_tagged(tmp_path, config,
                                                        capsys):
    """The canonicaliser prints its own report; this tool does not sign it."""
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed) - 1. ######")

    run(str(root), "--steps", "1")

    tally = [row for row in capsys.readouterr().out.splitlines()
             if "conflict(s)" in row]
    assert tally and not any(tool.SPEAKER_TAG in row for row in tally)


def test_the_tag_is_cyan_whatever_the_line_means():
    for key in ("bold", "dim", "ok", "warn", tool.FAILED):
        assert tool.speak("x", key, True).startswith(
            tool.SPEAKER_COLOUR + tool.SPEAKER_TAG)


def test_emphasis_becomes_cyan_and_meaning_keeps_its_colour():
    # "bold" and "dim" say how loudly, not what -- so they are the tool's own
    # colour. "warn" says something wants a look, and stays yellow.
    assert "\033[1;96m" in tool.speak("x", "bold", True)
    assert "\033[2;96m" in tool.speak("x", "dim", True)
    assert "\033[93m" in tool.speak("x", "warn", True)
    assert "96m" not in tool.speak("x", "warn", True).split(
        tool.SPEAKER_TAG)[1]


def test_a_multi_line_message_is_tagged_once_and_aligned_after():
    spoken = tool.speak("first\n    -> second", "dim", False).splitlines()
    assert spoken[0].startswith(tool.SPEAKER_TAG)
    assert spoken[1].startswith(tool.SPEAKER_GUTTER + " ")
    assert tool.SPEAKER_TAG not in spoken[1]


def test_a_move_pair_puts_both_paths_in_one_column():
    spoken = tool.speak("F9c heading:\n" + tool.move_pair(r"c:\a\x.211.jpg", r"c:\a\x.jpg"),
                        "warn", False).splitlines()
    assert spoken[1].index(r"c:\a\x.211.jpg") == spoken[2].index(r"c:\a\x.jpg")


@pytest.mark.parametrize("key, source, target", [
    ("warn", "\033[93m", "\033[33m"),
    ("dim", "\033[2;96m", "\033[2;36m"),
    ("bold", "\033[1;96m", "\033[1;36m"),
])
def test_a_move_target_is_the_source_colour_one_step_darker(key, source, target):
    spoken = tool.speak(tool.move_pair("a", "b"), key, True).splitlines()
    assert source + tool.MOVE_FROM_PREFIX in spoken[0]
    assert target + tool.MOVE_TO_PREFIX in spoken[1]


def test_a_blank_line_stays_a_blank_line():
    assert tool.speak("\nsomething", "bold", False).splitlines()[0] == ""


def test_no_colour_leaves_the_tag_and_drops_the_escapes(tmp_path, config,
                                                        capsys):
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed)__08.14.02 - Lens tests")

    run(str(root), "--steps", "2", "--no-colour")

    out = capsys.readouterr().out
    assert tool.SPEAKER_TAG in out
    assert "\033[" not in out


def test_a_clean_run_ends_in_an_all_clear_banner(tmp_path, config, capsys):
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed)__08.14.02 - Lens tests")

    assert run(str(root), "--steps", "2") == 0

    out = capsys.readouterr().out
    assert "ALL CLEAR" in out
    assert "ISSUE(S) TO ADDRESS" not in out
    # In a frame, not loose in the report.
    assert any("ALL CLEAR" in row for row in framed(out))


def test_every_step_closes_with_its_own_verdict(tmp_path, config, capsys):
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed)__08.14.02 - Lens tests")

    run(str(root), "--steps", "2,6")

    out = capsys.readouterr().out
    assert "STEP 2 OK" in out
    assert "STEP 6 OK" in out


def test_a_step_that_found_something_says_so_in_its_own_frame(tmp_path, config,
                                                              capsys):
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed)__08.14.02 - Lens tests")
    junk = root / "2026" / "07. July" / "Random Junk Folder"
    junk.mkdir()

    run(str(root), "--steps", "2")

    out = capsys.readouterr().out
    assert "STEP 2 LEFT 1 THING(S) TO ADDRESS" in out
    # And again at the end, where the whole run's findings are gathered.
    assert out.count("NON-COMPLIANT FOLDERS") == 2


def test_the_end_of_run_banner_counts_the_issues(tmp_path, config, capsys):
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed)__08.14.02 - Lens tests")
    (root / "2026" / "07. July" / "Random Junk Folder").mkdir()
    (root / "2026" / "07. July" / "Another Junk Folder").mkdir()

    run(str(root), "--steps", "2")

    out = capsys.readouterr().out
    assert "ISSUES TO ADDRESS  (2)" in out
    assert "2 ISSUE(S) TO ADDRESS" in out
    assert "ALL CLEAR" not in out


def test_a_dry_run_with_changes_pending_says_which_it_was(tmp_path, config,
                                                          capsys):
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed) - 1. ######")

    assert run(str(root), "--steps", "1") == 1

    out = capsys.readouterr().out
    assert "DRY RUN -- CHANGES PENDING" in out
    assert "Re-run with --apply" in out


def test_quiet_still_prints_the_verdict(tmp_path, config, capsys):
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed)__08.14.02 - Lens tests")

    run(str(root), "--steps", "2", "--quiet")

    out = capsys.readouterr().out
    assert "ALL CLEAR" in out
    assert "SUMMARY" in out


def test_the_summary_is_the_last_thing_printed(tmp_path, config, capsys):
    root = make_archive(tmp_path)
    make_event(root, "2026-07-15_(Wed)__08.14.02 - Lens tests")

    run(str(root), "--steps", "2")

    rows = [row for row in capsys.readouterr().out.splitlines() if row.strip()]
    assert "ALL CLEAR" in "\n".join(rows[-6:])


def test_frames_fall_back_to_ascii_on_a_legacy_code_page(monkeypatch, capsys):
    """A console that cannot encode a box character gets one made of "+"."""
    class Cp1250Stdout:
        encoding = "cp1250"

    monkeypatch.setattr(tool.sys, "stdout", Cp1250Stdout())
    assert tool.frame_chars()["h"] == "-"
    assert tool.glyph("tick") == "[+]"


def test_issues_are_grouped_deduplicated_and_ordered():
    flags = [
        (2, tool.NON_COMPLIANT, "c:\\a", "no shape"),
        (2, tool.REFUSED_PATHS, "c:\\j", "junction"),
        (4, tool.REFUSED_PATHS, "c:\\j", "junction"),   # the same one again
        (6, tool.RENAME_FAILURES, "c:\\b", "in use"),
    ]
    groups = tool.group_issues(flags)
    assert [heading for heading, _items, _hidden in groups] == [
        tool.RENAME_FAILURES, tool.REFUSED_PATHS, tool.NON_COMPLIANT]
    assert [len(items) for _heading, items, _hidden in groups] == [1, 1, 1]


def test_a_step_verdict_holds_back_the_long_tail():
    flags = [(1, tool.PARK_FAILURES, "c:\\%d" % index, None)
             for index in range(tool.STEP_VERDICT_ITEMS + 5)]
    (_heading, items, hidden), = tool.group_issues(
        flags, limit=tool.STEP_VERDICT_ITEMS)
    assert len(items) == tool.STEP_VERDICT_ITEMS
    assert hidden == 5


# --------------------------------------------------------------------------
# Step 6 -- a group's start follows its earliest day; undated groups (C1a)
# --------------------------------------------------------------------------

def test_a_group_whose_earliest_child_is_earlier_takes_that_childs_start(
        tmp_path, config):
    """C5/C11: the start date moves back with the earliest dated child."""
    root = make_archive(tmp_path)
    group = make_group(root, "2026-07-19_(Sun)__11.34.52 - Dolina", {
        "2026-07-18_(Sat)__21.30.31 - wieczorem": ["2026-07-18_(Sat)__21.30.31"],
        "2026-07-19_(Sun)__08.24.39 - o poranku": ["2026-07-19_(Sun)__08.24.39"],
    })
    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    assert month_entries(group) == [
        "2026-07-18_(Sat)__21.30.31___GROUP___[ Dolina ]"
        "___2026-07-19_(Sun)__08.24.39_(n=2)"]


def test_a_group_whose_first_day_is_later_moves_forward(tmp_path, config):
    """C11: a group that lost its first day no longer claims it."""
    root = make_archive(tmp_path)
    group = make_group(
        root, "2026-07-14_(Tue)__08.00.00___GROUP___[ Sopot ]___2026-07-14_(Tue)__16.20.31_(n=1)", {
            "2026-07-16_(Thu)__09.10.44": ["2026-07-16_(Thu)__09.10.44"],
        })
    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    assert month_entries(group) == [
        "2026-07-16_(Thu)__09.10.44___GROUP___[ Sopot ]___2026-07-16_(Thu)__09.10.44_(n=1)"]


def test_a_stray_file_older_than_every_day_does_not_retime_the_group(
        tmp_path, config):
    """N6: one misfiled shot is not a start; the group is reported, not renamed."""
    root = make_archive(tmp_path)
    name = "2026-07-15_(Wed)__08.14.02___GROUP___[ Sopot ]___2026-07-15_(Wed)__08.14.02_(n=1)"
    group = make_group(root, name, {
        "2026-07-15_(Wed)__08.14.02": ["2026-07-15_(Wed)__08.14.02",
                                       "2025-01-02_(Thu)__10.00.00"],
    })
    run(str(root), "--steps", "6", "--apply", "--yes")
    assert month_entries(group) == [name]


def test_an_undated_folder_holding_days_is_stamped_as_a_group(tmp_path, config):
    """C1a: its name becomes the description; the parent counts it at once."""
    root = make_archive(tmp_path)
    trip = make_group(root, "2026-07-15_(Wed) - Hiszpania", {
        "2026-07-15_(Wed)__08.14.02": ["2026-07-15_(Wed)__08.14.02"],
    })
    back = trip / "Powrot"
    for stamp in ("2026-07-17_(Fri)__01.02.44", "2026-07-17_(Fri)__02.01.29"):
        (back / stamp).mkdir(parents=True)
        (back / stamp / ("%s__f1.7__SG23U.jpg" % stamp)).write_bytes(b"x")

    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    assert month_entries(trip) == [
        "2026-07-15_(Wed)__08.14.02___GROUP___[ Hiszpania ]"
        "___2026-07-17_(Fri)__02.01.29_(n=2)"]
    renamed = trip.parent / month_entries(trip)[0]
    assert sorted(path.name for path in renamed.iterdir()) == [
        "2026-07-15_(Wed)__08.14.02",
        "2026-07-17_(Fri)__01.02.44___GROUP___[ Powrot ]___2026-07-17_(Fri)__02.01.29_(n=2)",
    ]


def test_an_undated_folder_at_month_level_is_stamped_too(tmp_path, config):
    root = make_archive(tmp_path)
    trip = make_group(root, "Norway", {
        "2026-07-20_(Mon)__09.00.00": ["2026-07-20_(Mon)__09.00.00"],
        "2026-07-21_(Tue)__10.00.00": ["2026-07-21_(Tue)__18.00.00"],
    })
    assert run(str(root), "--steps", "6", "--apply", "--yes") == 0
    assert month_entries(trip) == [
        "2026-07-20_(Mon)__09.00.00___GROUP___[ Norway ]"
        "___2026-07-21_(Tue)__18.00.00_(n=2)"]


@pytest.mark.parametrize("special", ["__EMPTY_SUBFOLDERS", "___OTHER", "_misc"])
def test_a_special_folder_holding_days_is_never_stamped(tmp_path, config, special):
    root = make_archive(tmp_path)
    trip = make_group(root, "2026-07-15_(Wed) - Sopot", {
        "2026-07-15_(Wed)__08.14.02": ["2026-07-15_(Wed)__08.14.02"],
    })
    inner = trip / special / "2026-07-16_(Thu)__09.10.44"
    inner.mkdir(parents=True)
    (inner / "2026-07-16_(Thu)__09.10.44__f1.7__SG23U.jpg").write_bytes(b"x")
    run(str(root), "--steps", "6", "--apply", "--yes")
    renamed = trip.parent / month_entries(trip)[0]
    assert special in [path.name for path in renamed.iterdir()]


def test_a_folder_holding_only_its_hash_manifest_is_parked_as_empty(tmp_path, config):
    """M9: a manifest is not a file of the event, so it does not keep one live."""
    root = make_archive(tmp_path)
    folder = make_event(root, "2026-07-15_(Wed)__00.00.00 - __TO_SPLIT__(EMPTY)",
                        images=0)
    (folder / "__HASHES").mkdir()
    (folder / "__HASHES" / "manifest.tsv").write_text("# archive-manifest v1\n")

    assert run(str(root), "--steps", "1", "--apply", "--yes") == 0

    parked = july_of(root) / PARKING / "2026-07-15_(Wed)__00.00.00 - __TO_SPLIT__(f=1_EMPTY)"
    assert (parked / "__HASHES" / "manifest.tsv").is_file()     # moved, never deleted (T1)
    assert not folder.exists()


def test_the_front_door_re_exports_every_name_its_parts_define():
    """``restructure_archive.py`` is a facade over the ``restructure`` package.

    Callers, the compliance checker and these tests all reach the tool through
    it, so a name added to a part and not re-exported would be a name that
    exists and cannot be found.
    """
    import ast

    package = TOOL_PATH.parent / "restructure"
    parts = sorted(path for path in package.glob("*.py") if path.stem != "__init__")
    assert parts, "the restructure package has gone"
    for path in parts:
        module = getattr(tool, path.stem)
        for node in ast.parse(path.read_text(encoding="utf-8")).body:
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                names = [node.name]
            elif isinstance(node, ast.Assign):
                names = [name.id for target in node.targets
                         for name in ast.walk(target) if isinstance(name, ast.Name)]
            else:
                continue
            for name in names:
                assert getattr(tool, name) is getattr(module, name), (path.stem, name)
