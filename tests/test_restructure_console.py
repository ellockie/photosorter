"""What a run prints: the framed verdicts, whose voice a line is in, and the
non-compliant folders gathered at the end.

Mirrors ``tools/restructure/console.py`` and ``issues.py``.
"""

import pytest

from tests.restructure_support import (
    config, fake_grouper, make_archive, make_event, run, tool,
)  # noqa: F401 -- fixtures are found by name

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
