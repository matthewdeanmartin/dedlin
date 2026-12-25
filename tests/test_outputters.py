"""What reaches the screen, or the speakers."""

import sys
from types import SimpleNamespace

import pytest

from dedlin.__main__ import parse_arguments, run
from dedlin.outputters import rich_output, talking_outputter
from dedlin.outputters.plain import plain_printer
from tests.test_cli import dedlin


@pytest.fixture
def voice(monkeypatch):
    """A new talking printer, for each test to find a voice or not"""
    monkeypatch.setattr(talking_outputter, "talking_printer", talking_outputter.TalkingPrinter())


@pytest.mark.parametrize(
    ("arguments", "expected"),
    [
        (("text",), "text\n"),
        (("text", ""), "text"),
        (("text\n",), "text\n"),
        (("text", "\n", 3), "   3 : text\n"),
        ((None,), "\n"),
    ],
)
def test_plain(capsys, arguments, expected):
    plain_printer(*arguments)
    assert capsys.readouterr().out == expected


def test_python_messages_are_separate_and_unchanged(capsys):
    path = r"C:\a very long folder name\that does not fit on a line of eighty characters\x.py"
    rich_output.printer(f"Editing {path}")
    rich_output.printer("[Control C] to exit [bold]")
    assert capsys.readouterr().out == f"Editing {path}\n[Control C] to exit [bold]\n"


def test_python_lines_are_numbered_and_never_cut_off(capsys):
    line = "x = [" + ", ".join(str(number) for number in range(100)) + "]"
    rich_output.printer(line, start_line=7)
    rich_output.printer("", start_line=8)
    shown = capsys.readouterr().out
    assert shown.split()[0] == "7"
    assert "".join(shown.split()[1:-1]) == line.replace(" ", "")
    assert shown.split()[-1] == "8"


def test_blind_mode_without_a_voice_shows_text(monkeypatch, voice, capsys, tmp_path):
    monkeypatch.setitem(sys.modules, "pyttsx3", None)
    path = tmp_path / "notes.txt"
    path.write_text("one\ntwo\n", encoding="utf-8")
    dedlin("--blind-mode", "exec", path, "-c", "LIST")
    shown = capsys.readouterr().out.splitlines()
    assert shown.count(talking_outputter.NO_VOICE) == 1
    assert "   1 : one" in shown
    assert "   2 : two" in shown


def test_blind_mode_when_the_computer_has_no_voices(monkeypatch, voice, capsys):
    def init():
        raise RuntimeError("eSpeak not installed")

    monkeypatch.setitem(sys.modules, "pyttsx3", SimpleNamespace(init=init))
    talking_outputter.printer("hello")
    assert capsys.readouterr().out.splitlines() == [talking_outputter.NO_VOICE, "hello"]


def test_blind_mode_speaks(monkeypatch, voice, capsys):
    said = []
    engine = SimpleNamespace(say=said.append, runAndWait=lambda: said.append("(aloud)"))
    monkeypatch.setitem(sys.modules, "pyttsx3", SimpleNamespace(init=lambda: engine))
    talking_outputter.printer("hello")
    talking_outputter.printer("one", start_line=1)
    assert said == ["hello", "(aloud)", "line 1: one", "(aloud)"]
    assert capsys.readouterr().out == ""


def test_blind_mode_status_has_no_decoration(monkeypatch):
    monkeypatch.setitem(sys.modules, "pyttsx3", None)
    monkeypatch.setattr("builtins.input", lambda *_: "QUIT")
    app = run(parse_arguments(["--blind-mode"]))
    assert app.status_message() == "Current line 0 of 0"
