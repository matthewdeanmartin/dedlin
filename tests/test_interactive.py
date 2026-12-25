"""Real keystrokes through prompt_toolkit, without needing a terminal."""

import builtins

import pytest
from prompt_toolkit.application import create_app_session
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput

import dedlin.command_sources as command_sources
import dedlin.document_sources as document_sources
from dedlin import InteractiveGenerator, PrefillInputter, SimpleInputter
from tests.test_dsl import Session

CTRL_A, CTRL_C, CTRL_D, ENTER = "\x01", "\x03", "\x04", "\r"


class SavedSession(Session):
    """An editor that also knows what ended up in the file"""

    saved: bytes


@pytest.fixture
def type_keys(monkeypatch, tmp_path):
    for module in ("line_editor", "ui_exit", "main"):
        monkeypatch.setattr(f"dedlin.{module}.is_interactive", lambda: True)

    def session(keys, answers=(), vim=False, file=True):
        """Type keys, and give answers to questions. Running out of either is an error."""
        for editor in (command_sources.COMMAND_EDITOR, document_sources.TEXT_EDITOR):
            monkeypatch.setattr(editor, "session", None)
        remaining = iter(answers)
        monkeypatch.setattr(builtins, "input", lambda *_: next(remaining))
        path = tmp_path / "notes.txt"
        path.write_bytes(b"one\ntwo\nthree\n")
        said = []
        with create_pipe_input() as pipe, create_app_session(input=pipe, output=DummyOutput()):
            pipe.send_text(keys)
            app = SavedSession(
                InteractiveGenerator(),
                SimpleInputter(),
                PrefillInputter(),
                lambda text, end="\n", start_line=0: said.append(text),
            )
            app.vim_mode = vim
            app.entry_point(str(path) if file else None)
        assert not list(remaining), "Fewer questions than expected"
        app.said = said
        app.saved = path.read_bytes()
        return app

    return session


def test_edit_starts_from_the_existing_text(type_keys):
    app = type_keys(f"3 EDIT\r{CTRL_A}NEW {ENTER}EXIT\r")
    assert app.saved == b"one\ntwo\nNEW three\n"


def test_ctrl_c_in_edit_leaves_the_line_alone(type_keys):
    app = type_keys(f"2\r junk{CTRL_C}QUIT\r")
    assert app.doc.lines == ["one", "two", "three"]
    assert not app.doc.dirty


def test_ctrl_c_leaves_insert_and_text_is_logged(type_keys):
    app = type_keys(f"2 INSERT\ra{ENTER}b{ENTER}{CTRL_C}EXIT\r")
    assert app.saved == b"one\na\nb\ntwo\nthree\n"
    assert "2 INSERT a\n3 INSERT b" in [command.format() for command in app.history]


def test_pasting_many_lines_inserts_many_lines(type_keys):
    app = type_keys(f"1 INSERT\r\x1b[200~a\nb\x1b[201~{ENTER}{CTRL_C}EXIT\r")
    assert app.saved == b"a\nb\none\ntwo\nthree\n"


@pytest.mark.parametrize("key", [CTRL_C, CTRL_D, "QUIT\r"])
@pytest.mark.parametrize(("answer", "saved"), [("y", b"two\nthree\n"), ("n", b"one\ntwo\nthree\n")])
def test_leaving_asks_about_changes(type_keys, key, answer, saved):
    assert type_keys(f"1 DELETE\r{key}", [answer]).saved == saved


@pytest.mark.parametrize("key", [CTRL_C, CTRL_D, "QUIT\r"])
@pytest.mark.parametrize("answer", ["c", ""])
def test_leaving_can_be_cancelled(type_keys, key, answer):
    app = type_keys(f"1 DELETE\r{key}1 DELETE\rEXIT\r", [answer])
    assert app.saved == b"three\n"


def test_ctrl_c_without_changes_can_be_declined(type_keys):
    assert type_keys(f"{CTRL_C}1 DELETE\rEXIT\r", ["n"]).saved == b"two\nthree\n"


def test_exit_without_file_name_can_be_cancelled(type_keys, tmp_path):
    other = tmp_path / "other.txt"
    app = type_keys("1 INSERT x\rEXIT\rEXIT\r", ["", str(other)], file=False)
    assert app.file_path == other
    assert other.read_text(encoding="utf-8") == "x\n"


def test_bad_command_does_not_end_the_session(type_keys):
    assert type_keys("1 COPY abc\r1 DELETE\rEXIT\r").saved == b"two\nthree\n"


def test_vim_mode_refuses_the_obvious_exits(type_keys):
    app = type_keys(f"1 DELETE\rQUIT\rEXIT\rHELP\r{CTRL_C}{CTRL_D}:q\r:q!\r", vim=True)
    assert app.saved == b"one\ntwo\nthree\n"
    assert [text.split(":")[0] for text in app.said] == ["E492", "E492", "E149", "Type  ", "Type  ", "E37"]


@pytest.mark.parametrize("way_out", [":wq", ":x", "ZZ"])
def test_vim_mode_saves_the_way_vim_does(type_keys, way_out):
    app = type_keys(f"1 DELETE\r{way_out}\r", vim=True)
    assert app.saved == b"two\nthree\n"
    assert app.said[-1].endswith("2L, 10B written")


def test_vim_mode_without_a_file_name(type_keys):
    app = type_keys("1 INSERT x\r:wq\r:q!\r", vim=True, file=False)
    assert app.said == ["E32: No file name"]


def test_inline_edits_are_logged_for_replay(type_keys):
    app = type_keys(f"3\r{CTRL_A}NEW {ENTER}EXIT\r")
    assert "3 EDIT NEW three" in [command.format() for command in app.history]


def test_ctrl_c_during_a_command_keeps_the_session(type_keys, monkeypatch):
    def interrupted(*_):
        raise KeyboardInterrupt

    monkeypatch.setattr("dedlin.document.Document.sort", interrupted)
    app = type_keys("SORT\r1 DELETE\rEXIT\r")
    assert "Interrupted" in app.said
    assert app.saved == b"two\nthree\n"


def test_saving_over_a_folder_is_refused(type_keys, tmp_path):
    app = type_keys("1 INSERT x\rSAVE\rQUIT\r", [str(tmp_path), "n"], file=False)
    assert f"{tmp_path} is a folder, can't save" in app.said


def test_vim_mode_gives_no_feedback(type_keys):
    assert type_keys("SORT\r1 LIST\r:q!\r", vim=True).said == ["one"]
