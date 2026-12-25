from pathlib import Path

import dedlin.file_system as file_system
from dedlin.basic_types import Command, Commands, LineRange, Phrases
from dedlin.command_sources import InMemoryCommandGenerator
from dedlin.document import Document
from dedlin.document_sources import InMemoryInputter
from dedlin.main import Dedlin


def test_lorem_bug_repro():
    """LOREM command should be able to generate more than 20 lines."""
    doc = Document(InMemoryInputter([]), InMemoryInputter([]), [])
    # 1,50 LOREM should generate 50 lines
    doc.lorem(LineRange(start=1, offset=49))
    assert len(doc.lines) == 50


def test_search_bug_repro():
    """SEARCH command should display correct line numbers."""
    doc = Document(InMemoryInputter([]), InMemoryInputter([]), ["apple", "banana", "cherry", "apple pie"])
    results = list(doc.search(LineRange(1, 3), "apple"))
    line_numbers = [str(r[0]) for r in results]
    assert line_numbers == ["1", "4"]


def test_move_command_bug_repro(tmp_path: Path):
    """Dedlin.entry_point should call doc.move for MOVE command."""
    # Move line 1 to position 3 (after line 2)
    # LineRange(1, 0) is just line 1.
    commands = [
        Command(Commands.MOVE, line_range=LineRange(1, 0), phrases=Phrases(("3",))),
        Command(Commands.EXIT),
    ]
    lines = ["line 1", "line 2", "line 3"]

    # We need to write lines to a file first because entry_point reads from it
    p = tmp_path / "test_move_repro.txt"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")

    try:
        app = Dedlin(
            inputter=InMemoryCommandGenerator(commands),
            insert_document_inputter=InMemoryInputter([]),
            edit_document_inputter=InMemoryInputter([]),
            outputter=lambda text, end="", start_line=0: None,
        )
        app.entry_point(file_name=str(p))
        # Moving line 1 to position 3: ["line 2", "line 1", "line 3"]
        assert app.doc is not None
        assert app.doc.lines == ["line 2", "line 1", "line 3"]
    finally:
        if p.exists():
            p.unlink()


def test_read_file_crlf_bug_repro(tmp_path: Path):
    """read_file should correctly handle CRLF."""
    p = tmp_path / "test_crlf_repro.txt"
    with open(p, "wb") as f:
        f.write(b"line1\r\nline2\r\n")
    try:
        lines = file_system.read_file(p)
        assert lines == ["line1", "line2"]
    finally:
        if p.exists():
            p.unlink()


def test_save_without_filename_crash_repro(monkeypatch):
    """Launch without a file name, save, and give no name when asked."""
    said = []
    monkeypatch.setattr("builtins.input", lambda _: "")
    app = Dedlin(
        inputter=InMemoryCommandGenerator([Command(Commands.SAVE), Command(Commands.EXIT)]),
        insert_document_inputter=InMemoryInputter([]),
        edit_document_inputter=InMemoryInputter([]),
        outputter=lambda text, end="", start_line=0: said.append(text),
    )
    assert app.entry_point() == 0
    assert said.count("No file name specified, can't save") == 2
