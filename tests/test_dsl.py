"""What commands do to the document, starting from the text a user would type."""

import pytest

from dedlin import Dedlin, StringCommandGenerator
from dedlin.basic_types import Commands, Phrases
from dedlin.document_sources import InMemoryInputter
from dedlin.parsers import extract_phrases, parse_command
from dedlin.utils.exceptions import DedlinException

FIVE = ("one", "two", "three", "four", "five")


class Session(Dedlin):
    """An editor that remembers what it said"""

    said: list[str]


def run(source, lines=FIVE, **options):
    """Run commands and return the app, with everything it said in app.said"""
    said = []
    app = Session(
        StringCommandGenerator(source),
        InMemoryInputter([]),
        InMemoryInputter([]),
        lambda text, end="\n", start_line=0: said.append(text),
        headless=True,
        history=False,
        **options,
    )
    app.halt_on_error = False
    app.said = said
    app.exit_code = app.entry_point(initial_lines=list(lines))
    return app


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("5 INSERT X", ["one", "two", "three", "four", "X", "five"]),
        ("1 INSERT X", ["X", "one", "two", "three", "four", "five"]),
        ("INSERT X", ["one", "X", "two", "three", "four", "five"]),
        ("3 CURRENT\nINSERT X", ["one", "two", "three", "X", "four", "five"]),
        ("4 EDIT X", ["one", "two", "three", "X", "five"]),
        ("$ EDIT X", ["one", "two", "three", "four", "X"]),
        ("EDIT X", ["X", "two", "three", "four", "five"]),
        ("2,3 UPPER", ["one", "TWO", "THREE", "four", "five"]),
        ("UPPER", ["ONE", "TWO", "THREE", "FOUR", "FIVE"]),
        ("3,5 SORT", ["one", "two", "five", "four", "three"]),
        ("1,2 REVERSE", ["two", "one", "three", "four", "five"]),
        (",3 DELETE", ["four", "five"]),
        ("REPLACE two ''", ["one", "", "three", "four", "five"]),
    ],
)
def test_commands_respect_their_range(source, expected):
    app = run(source)
    assert app.doc.lines == expected
    assert app.doc.dirty
    assert app.exit_code == 0


@pytest.mark.parametrize("change", ["UPPER", "REPLACE one ONE", "1 EDIT X", "2,3 SORT", "1 INSERT X", "1,2 MOVE 5"])
def test_undo_reverts_only_the_last_change_and_redo_brings_it_back(change):
    before = run("2 DELETE").doc.lines
    after = run(f"2 DELETE\n{change}").doc.lines
    assert after != before
    assert run(f"2 DELETE\n{change}\nUNDO").doc.lines == before
    assert run(f"2 DELETE\n{change}\nUNDO\nREDO").doc.lines == after


def test_redo_repeats_the_last_command():
    assert run("1 DELETE\nREDO").doc.lines == ["three", "four", "five"]


@pytest.mark.parametrize(
    "nonsense",
    [
        "1 COPY abc",
        "1,2 MOVE 99",
        "1,2 MOVE 2",
        "5,3 DELETE",
        "5,3 UPPER",
        "9 EDIT X",
        "1,99 DELETE",
        "CENTER",
        "SEARCH 'open",
        "FROBNICATE",
        "BROWSE https://example.com",
    ],
)
def test_nonsense_fails_without_changing_anything(nonsense):
    app = run(nonsense)
    assert app.doc.lines == list(FIVE)
    assert not app.doc.dirty
    assert app.exit_code == 1


@pytest.mark.parametrize("command", ["99 CURRENT", "99 SPELL", "99 REPLACE a b"])
def test_current_line_stays_in_the_document(command):
    app = run(f"{command}\nLIST")
    assert app.doc.current_line <= 5


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("don't do", ("don't", "do")),
        (r"C:\temp\new.ed", (r"C:\temp\new.ed",)),
        (r'"C:\my files\new.ed"', (r"C:\my files\new.ed",)),
        (r'"\d+ x" y', (r"\d+ x", "y")),
        (r'"say \"hi\"" \\server', ('say "hi"', r"\\server")),
        (r"'a \ b' '\'", (r"a \ b", "\\")),
        ('"a b", "c"', ("a b", "c")),
        ('a ""', ("a", "")),
        ("a,b c", ("a,b", "c")),
        ("", ()),
    ],
)
def test_quotes(text, expected):
    assert extract_phrases(text) == Phrases(expected)


def test_unclosed_quote_is_an_error():
    assert extract_phrases('"a b') is None


@pytest.mark.parametrize(
    "text",
    [
        '2 INSERT say "hi" there',
        "2 INSERT   indented",
        "2 INSERT",
        'REPLACE a ""',
        'REPLACE "" b',
        'REPLACE "a\tb" c',
        r'REPLACE "a\\" "b c"',
        "REPLACE \"'tis\" it's",
    ],
)
def test_history_can_be_replayed(text):
    command = parse_command(text, 1, 5, headless=True)
    assert parse_command(command.format(), 1, 5, headless=True) == command


def test_multiline_comments_stay_comments():
    app = run("HELP")
    comments = [command.format() for command in app.history if command.comment]
    assert all(line.startswith("#") for comment in comments for line in comment.split("\n"))


@pytest.mark.parametrize("command", ["MACRO x.ed", "EXPORT", "CRASH", "1 TRANSFER x"])
def test_untrusted_users_cannot_reach_other_files(command):
    with pytest.raises(DedlinException, match="disabled"):
        run(command, untrusted_user=True)


def test_untrusted_adds_to_other_disabled_commands():
    with pytest.raises(DedlinException, match="disabled"):
        run("MACRO x.ed", untrusted_user=True, disabled_commands=[Commands.SORT])


def shown(source, lines=FIVE):
    """What a command prints, without the status lines"""
    return [text for text in run(source, lines).said if not text.startswith("Current line")]


def test_search_ignores_case_and_keeps_line_numbers():
    app = run("2,4 SEARCH T")
    assert [text for text in app.said if text in FIVE] == ["two", "three"]
    assert app.doc.current_line == 1


def test_jumpto_moves_to_the_first_match():
    app = run("1,5 JUMPTO O\nJUMPTO THREE")
    assert [text for text in app.said if text in FIVE] == ["one", "three"]
    assert app.doc.current_line == 3
    assert run("JUMPTO nowhere").doc.current_line == 1


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("LOOKAROUND x", ["1", "2", "x3", "4", "5", "---", "8", "9", "x10"]),
        ("3,4 LOOKAROUND x", ["x3", "4"]),
        ("LOOKAROUND 9", ["7", "8", "9", "x10"]),
        ("LOOKAROUND nowhere", []),
    ],
)
def test_lookaround_shows_context_without_repeating_lines(source, expected):
    assert shown(source, ["1", "2", "x3", "4", "5", "6", "7", "8", "9", "x10"]) == expected


def test_lookaround_joins_overlapping_context():
    assert shown("LOOKAROUND x", ["x1", "2", "x3", "4", "5", "6"]) == ["x1", "2", "x3", "4", "5"]


def test_page_continues_where_it_stopped():
    lines = [str(number) for number in range(12)]
    assert shown("PAGE\nPAGE\nPAGE", lines) == lines


def test_copy_and_push():
    assert run("1,2 COPY 6").doc.lines == [*FIVE, "one", "two"]
    assert run("1,2 COPY 1").doc.lines == ["one", "two", *FIVE]
    app = run('2 PUSH a "b c"')
    assert app.doc.lines == ["one", "a", "b c", "two", "three", "four", "five"]
    assert app.doc.current_line == 3


@pytest.mark.parametrize("command", ["9 PUSH x", "9 INSERT x"])
def test_adding_past_the_end_appends(command):
    assert run(command, []).doc.lines == ["x"]


def test_lorem_goes_where_it_is_told():
    lines = run("2,3 LOREM").doc.lines
    assert (len(lines), lines[0], lines[3]) == (7, "one", "two")
    assert len(run("9,10 LOREM", []).doc.lines) == 2


@pytest.mark.parametrize(
    ("topic", "expected"),
    [("", "Command format"), (" edit", "Edit Commands"), (" ALL", "String commands"), (" x", "Don't")],
)
def test_help(topic, expected):
    assert expected in "\n".join(shown(f"HELP{topic}"))


def test_history_lists_commands():
    assert "1 DELETE" in shown("1 DELETE\nHISTORY")


def test_halt_on_error_stops_at_the_first_failure():
    app = Session(
        StringCommandGenerator("NONSENSE\n1 DELETE"),
        InMemoryInputter([]),
        InMemoryInputter([]),
        lambda text, end="", start_line=0: None,
        headless=True,
        history=False,
    )
    with pytest.raises(DedlinException, match="NONSENSE"):
        app.entry_point(initial_lines=list(FIVE))
    assert app.doc is not None
    assert app.doc.lines == list(FIVE)


@pytest.mark.parametrize(
    ("source", "complaint"),
    [("MACRO missing.ed", "Macro file not found"), ("MACRO", "requires a file path"), ("EXPORT", "needs a file name")],
)
def test_failures_are_explained(source, complaint):
    app = run(source)
    assert any(complaint in text for text in app.said)
    assert app.exit_code == 1


def test_spell_suggests_corrections():
    assert shown("1 SPELL", ["a cieling"]) == ["a cieling (did you mean ceiling?)"]


def test_unsaved_changes_are_only_mentioned_when_they_are_lost():
    warning = "Warning: unsaved changes were discarded, use SAVE or EXIT to keep them"
    assert warning in run("1 DELETE").said
    assert warning not in run("LIST").said
    assert warning not in run("1 DELETE", dry_run=True).said
