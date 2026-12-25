"""
Run macros against files, and against a document that is already open.
"""

from pathlib import Path

import pytest

from dedlin import Dedlin, StringCommandGenerator
from dedlin.__main__ import parse_arguments, run
from dedlin.document_sources import InMemoryInputter
from dedlin.utils.exceptions import DedlinException

SAMPLES = Path(__file__).parent / "sample_macros"


def _run_sample(name: str, tmp_path: Path) -> tuple[list[str], list[str]]:
    """Run a sample macro on a copy of its input. Returns the lines before and after."""
    before = (SAMPLES / f"{name}_in.txt").read_text(encoding="utf-8")
    document = tmp_path / "document.txt"
    document.write_text(before, encoding="utf-8")
    app = run(parse_arguments(["macro", str(SAMPLES / f"{name}.ed"), str(document)]))
    assert app.exit_code == 0
    return before.splitlines(), document.read_text(encoding="utf-8").splitlines()


@pytest.mark.parametrize("name", ["grep", "sed", "walrus_facts1", "walrus_facts2"])
def test_sample_macro_writes_the_expected_file(name: str, tmp_path: Path):
    _, after = _run_sample(name, tmp_path)
    assert after == (SAMPLES / f"{name}_out.txt").read_text(encoding="utf-8").splitlines()


def test_grep_shows_only_matching_lines(tmp_path: Path, capsys):
    _run_sample("grep", tmp_path)
    shown = [line for line in capsys.readouterr().out.splitlines() if line.startswith("   ")]
    assert shown == ["   1 : This is a cat."]


def test_sample_macro_that_shuffles(tmp_path: Path):
    before, after = _run_sample("walrus_facts3", tmp_path)
    moved = before[19:22] + before[:19] + before[22:]
    assert sorted(after[:5]) == sorted(moved[:5])
    assert after[5:] == moved[5:]


def _run_headless_session(file_path: Path, command_source: str) -> Dedlin:
    results = []
    app = Dedlin(
        inputter=StringCommandGenerator(command_source),
        insert_document_inputter=InMemoryInputter([]),
        edit_document_inputter=InMemoryInputter([]),
        outputter=lambda text, end="", start_line=0: results.append(text),
        headless=True,
    )
    _ = app.entry_point(file_name=str(file_path))
    return app


def test_in_session_macro_runs_against_current_document(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    document = tmp_path / "notes.txt"
    document.write_text("alpha\n", encoding="utf-8")
    macro = tmp_path / "cleanup.ed"
    macro.write_text("1 REPLACE alpha beta\n", encoding="utf-8")

    app = _run_headless_session(document, "MACRO cleanup.ed")

    assert app.doc is not None
    assert app.doc.lines == ["beta"]


def test_nested_macro_resolves_relative_paths(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    document = tmp_path / "notes.txt"
    document.write_text("alpha\n", encoding="utf-8")
    macro_dir = tmp_path / "macros"
    macro_dir.mkdir()
    parent_macro = macro_dir / "parent.ed"
    child_macro = macro_dir / "child.ed"
    parent_macro.write_text("MACRO child.ed\n", encoding="utf-8")
    child_macro.write_text("1 REPLACE alpha beta\n", encoding="utf-8")

    app = _run_headless_session(document, "MACRO macros/parent.ed")

    assert app.doc is not None
    assert app.doc.lines == ["beta"]


def test_macro_recursion_is_rejected(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    document = tmp_path / "notes.txt"
    document.write_text("alpha\n", encoding="utf-8")
    macro_a = tmp_path / "a.ed"
    macro_b = tmp_path / "b.ed"
    macro_c = tmp_path / "c.ed"
    macro_a.write_text("MACRO b.ed\n", encoding="utf-8")
    macro_b.write_text("MACRO c.ed\n", encoding="utf-8")
    macro_c.write_text("MACRO a.ed\n", encoding="utf-8")

    with pytest.raises(DedlinException, match="Macro recursion detected"):
        _run_headless_session(document, "MACRO a.ed")


def test_macro_nesting_stops_after_level_three(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    document = tmp_path / "notes.txt"
    document.write_text("alpha\n", encoding="utf-8")
    macro_a = tmp_path / "a.ed"
    macro_b = tmp_path / "b.ed"
    macro_c = tmp_path / "c.ed"
    macro_d = tmp_path / "d.ed"
    macro_a.write_text("MACRO b.ed\n", encoding="utf-8")
    macro_b.write_text("MACRO c.ed\n", encoding="utf-8")
    macro_c.write_text("MACRO d.ed\n", encoding="utf-8")
    macro_d.write_text("1 REPLACE alpha beta\n", encoding="utf-8")

    with pytest.raises(DedlinException, match=r"Macro nesting limit reached \(3\)"):
        _run_headless_session(document, "MACRO a.ed")


@pytest.mark.parametrize("quit_command", ["QUIT", "EXIT"])
def test_macro_quit_and_exit_stop_the_full_app(tmp_path: Path, monkeypatch, quit_command: str):
    monkeypatch.chdir(tmp_path)
    document = tmp_path / "notes.txt"
    document.write_text("alpha\n", encoding="utf-8")
    macro = tmp_path / "stop.ed"
    macro.write_text(f"1 REPLACE alpha beta\n{quit_command}\n1 REPLACE beta gamma\n", encoding="utf-8")

    app = _run_headless_session(document, "MACRO stop.ed\n1 REPLACE beta omega")

    assert app.doc is not None
    assert app.doc.lines == ["beta"]
