"""The command line, judged by what ends up in the file."""

import io
import sys
from pathlib import Path

import pytest

from dedlin import __main__ as cli
from dedlin import file_system
from dedlin.history_feature import HistoryLog, user_state_dir


@pytest.fixture
def notes(tmp_path):
    path = tmp_path / "notes.txt"
    path.write_bytes(b"one\ntwo\nthree\n")
    return path


def dedlin(*words):
    return cli.run(cli.parse_arguments([str(word) for word in words])).exit_code


@pytest.mark.parametrize("words", [["notes.txt"], ["edit", "notes.txt"], ["--echo", "notes.txt"]])
def test_file_name_alone_means_edit(words):
    args = cli.parse_arguments(words)
    assert (args.subcommand, args.file) == ("edit", "notes.txt")


@pytest.mark.parametrize("words", [["--dry-run", "exec", "f", "-c", "D"], ["exec", "f", "-c", "D", "--dry-run"]])
def test_options_work_before_and_after_the_subcommand(words):
    assert cli.parse_arguments(words).dry_run


@pytest.mark.parametrize("words", [["notes.txt", "--no-such-option"], ["--untrusted"]])
def test_bad_options_are_rejected(words):
    with pytest.raises(SystemExit):
        cli.parse_arguments(words)


def test_repeated_commands(notes):
    assert dedlin("exec", notes, "-c", "1 DELETE", "-c", "1 UPPER", "-c", "SAVE") == 0
    assert notes.read_bytes() == b"TWO\nthree\n"


def test_quit_in_a_script_discards_with_a_warning(notes, capsys):
    assert dedlin("exec", notes, "-c", "1 DELETE", "-c", "QUIT") == 0
    assert notes.read_bytes() == b"one\ntwo\nthree\n"
    assert "unsaved changes were discarded" in capsys.readouterr().out


@pytest.mark.parametrize("newline", [b"\n", b"\r\n"])
def test_line_breaks_are_kept(notes, newline):
    notes.write_bytes(b"one" + newline + b"two" + newline)
    dedlin("exec", notes, "-c", "1 UPPER", "-c", "SAVE")
    assert notes.read_bytes() == b"ONE" + newline + b"two" + newline


def test_failure_stops_the_script_and_leaves_the_file_alone(notes, capsys):
    commands = ["-c", "1,2 DELETE", "-c", "1 COPY abc", "-c", "SAVE"]
    assert dedlin("--halt-on-error", "exec", notes, *commands) == 1
    assert notes.read_bytes() == b"one\ntwo\nthree\n"
    assert "abc" in capsys.readouterr().err


def test_crash_leaves_the_file_alone(notes):
    assert dedlin("exec", notes, "-c", "1 DELETE", "-c", "CRASH") == 1
    assert notes.read_bytes() == b"one\ntwo\nthree\n"


def test_unreadable_file_is_an_error_and_left_alone(notes):
    notes.write_bytes(b"caf\xe9\n")
    assert dedlin("exec", notes, "-c", "SAVE") == 1
    assert notes.read_bytes() == b"caf\xe9\n"


def test_export_writes_next_to_the_original(notes):
    notes.write_bytes(b"# Hi\n")
    assert dedlin("exec", notes, "-c", "EXPORT") == 0
    assert notes.read_bytes() == b"# Hi\n"
    assert notes.with_suffix(".html").read_bytes() == b"<h1>Hi</h1>\n"


def test_export_respects_dry_run(notes):
    dedlin("--dry-run", "exec", notes, "-c", "EXPORT")
    assert not notes.with_suffix(".html").exists()


def test_export_never_overwrites_html_source(tmp_path):
    page = tmp_path / "page.html"
    page.write_bytes(b"<p>hi</p>\n")
    assert dedlin("exec", page, "-c", "EXPORT") == 1
    assert page.read_bytes() == b"<p>hi</p>\n"


def test_vim_mode_does_not_trap_scripts(notes):
    assert dedlin("--vim-mode", "exec", notes, "-c", "1 DELETE", "-c", "EXIT") == 0
    assert notes.read_bytes() == b"two\nthree\n"


def test_untrusted_can_save_the_named_file_only(notes, tmp_path):
    macro = tmp_path / "other.ed"
    macro.write_text("1 DELETE\n", encoding="utf-8")
    assert dedlin("--untrusted", "exec", notes, "-c", "1 DELETE", "-c", "EXIT elsewhere.txt") == 0
    assert notes.read_bytes() == b"two\nthree\n"
    assert dedlin("--untrusted", "exec", notes, "-c", f"MACRO {macro}", "-c", "SAVE") == 1
    assert notes.read_bytes() == b"two\nthree\n"


def test_history_size_is_bounded(tmp_path, monkeypatch):
    monkeypatch.setenv("DEDLIN_STATE_DIR", str(tmp_path / "state"))
    log = HistoryLog(max_bytes=1000)
    for number in range(100):
        log.write_command_to_history_file(f"{number} INSERT some text", "\n")
    log.write_command_to_history_file("x" * 5000, "\n")
    files = sorted((tmp_path / "state").iterdir())
    assert [file.name for file in files] == ["history.ed", "history.old.ed"]
    assert all(file.stat().st_size <= 1000 for file in files)
    assert "99 INSERT some text" in files[0].read_text(encoding="utf-8")


def test_unwritable_history_is_not_fatal(tmp_path, monkeypatch, notes):
    blocker = tmp_path / "file"
    blocker.write_text("", encoding="utf-8")
    monkeypatch.setenv("DEDLIN_STATE_DIR", str(blocker / "state"))
    assert dedlin("exec", notes, "-c", "1 DELETE", "-c", "SAVE") == 0


@pytest.mark.parametrize(
    ("platform", "variable", "expected"),
    [
        ("win32", "LOCALAPPDATA", "base/dedlin"),
        ("linux", "XDG_STATE_HOME", "base/dedlin"),
        ("linux", None, "home/.local/state/dedlin"),
        ("darwin", None, "home/Library/Application Support/dedlin"),
    ],
)
def test_state_folder_per_platform(tmp_path, monkeypatch, platform, variable, expected):
    for name in ("DEDLIN_STATE_DIR", "LOCALAPPDATA", "XDG_STATE_HOME"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(sys, "platform", platform)
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path / "home")
    if variable:
        monkeypatch.setenv(variable, str(tmp_path / "base"))
    assert user_state_dir() == tmp_path / expected


def test_stream_writes_only_the_document(monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", io.StringIO("b\na\n"))
    assert dedlin("stream", "-c", "SORT", "-c", "EXIT") == 0
    assert capsys.readouterr() == ("a\nb\n", "")


def test_stream_reports_failures_apart_from_the_document(monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", io.StringIO("b\n"))
    assert dedlin("stream", "-c", "NONSENSE") == 1
    out, err = capsys.readouterr()
    assert out == "b\n"
    assert "NONSENSE" in err


@pytest.mark.parametrize(("option", "saved"), [("--dry-run", b"one\ntwo\nthree\n"), ("--diff", b"two\nthree\n")])
def test_diffs(notes, capsys, option, saved):
    assert dedlin(option, "exec", notes, "-c", "1 DELETE", "-c", "EXIT") == 0
    assert notes.read_bytes() == saved
    assert "\n-one\n two\n" in capsys.readouterr().out


def test_unwritable_file_is_a_failure(notes, monkeypatch):
    def refuse(*_):
        raise PermissionError("no")

    monkeypatch.setattr(file_system, "save_and_overwrite", refuse)
    assert dedlin("exec", notes, "-c", "1 DELETE", "-c", "EXIT") == 1


def test_crash_while_editing_keeps_unsaved_work_elsewhere(notes, monkeypatch, capsys):
    answers = iter(["1 DELETE", "CRASH"])
    monkeypatch.setattr("builtins.input", lambda *_: next(answers))
    assert dedlin(notes) == 1
    assert notes.read_bytes() == b"one\ntwo\nthree\n"
    recovery = Path(capsys.readouterr().err.split("Unsaved work is in ")[1].strip())
    assert recovery.read_bytes() == b"two\nthree\n"
