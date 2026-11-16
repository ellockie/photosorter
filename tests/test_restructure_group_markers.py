"""Step 6: marking and timing groups, naming one nobody has named (N11), and a
group's start following its earliest day (C1a, C5).

Mirrors ``tools/restructure/group_markers.py``.
"""

import pytest

from tests.restructure_support import (
    config, fake_grouper, make_archive, make_event, make_group, run,
)  # noqa: F401 -- fixtures are found by name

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
