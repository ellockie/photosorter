"""The run itself: confirmation, step ordering and exit codes, the journal, the
repeat passes of a dry run, and the front door re-exporting its parts.

Mirrors ``tools/restructure/runner.py`` and ``journal.py``.
"""

import json

from tests.restructure_support import (
    TOOL_PATH, config, fake_grouper, make_archive, make_event, make_run, opened_folders, run,
    tool,
)  # noqa: F401 -- fixtures are found by name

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
