"""Things that must hold for any input, not just the examples someone thought of."""

import os

from hypothesis import given, settings
from hypothesis import strategies as st

from dedlin import file_system
from dedlin.basic_types import Command, Commands, LineRange, Phrases
from dedlin.parsers import extract_phrases, parse_command
from tests.test_dsl import run

ONE_LINE = st.text(st.characters(exclude_characters="\r\n", exclude_categories=["Cs"]))
RANGES = st.builds(LineRange, start=st.integers(1, 50), offset=st.integers(0, 50))
SMALL_NUMBERS = st.integers(1, 6)

RANGE_COMMANDS = ["LIST", "DELETE", "SORT", "REVERSE", "SHUFFLE", "UPPER", "TITLE", "STRIP", "SPELL", "LOREM", "PAGE"]
EDITS = st.one_of(
    st.builds("{},{} {}".format, SMALL_NUMBERS, SMALL_NUMBERS, st.sampled_from(RANGE_COMMANDS)),
    st.builds("{},{} {} {}".format, SMALL_NUMBERS, SMALL_NUMBERS, st.sampled_from(["COPY", "MOVE"]), SMALL_NUMBERS),
    st.builds("{} {} {}".format, SMALL_NUMBERS, st.sampled_from(["INSERT", "EDIT", "PUSH", "CENTER"]), ONE_LINE),
    st.builds("{} CURRENT".format, SMALL_NUMBERS),
    st.builds("REPLACE {} {}".format, st.sampled_from("abc"), st.sampled_from("xyz")),
    st.sampled_from(["UNDO", "REDO", "PAGE"]),
)


@given(st.lists(ONE_LINE, max_size=5).filter(any))
def test_phrases_survive_being_written_and_read(parts):
    assert extract_phrases(Phrases(tuple(parts)).format()) == Phrases(tuple(parts))


@given(
    st.sampled_from([Commands.REPLACE, Commands.SEARCH, Commands.PUSH, Commands.COPY, Commands.MOVE]),
    RANGES,
    st.lists(ONE_LINE, min_size=1, max_size=3).filter(any),
)
def test_commands_survive_being_written_and_read(name, line_range, parts):
    command = Command(name, line_range, Phrases(tuple(parts)))
    assert parse_command(command.format(), 1, 100, headless=True) == command


@given(st.sampled_from([Commands.INSERT, Commands.EDIT]), st.integers(1, 50), ONE_LINE)
def test_raw_text_survives_being_written_and_read(name, line_number, text):
    command = Command(name, LineRange(line_number, 0), Phrases((text,)))
    assert parse_command(command.format(), 1, 100, headless=True) == command


@given(st.text(), st.integers(0, 10), st.integers(0, 10), st.booleans())
def test_parser_never_crashes_and_remembers_what_was_typed(text, current_line, document_length, headless):
    command = parse_command(text, current_line, document_length, headless)
    assert command.validate()
    assert command.original_text is not None


@given(st.lists(ONE_LINE, max_size=5), st.lists(EDITS, max_size=8))
def test_no_sequence_of_commands_breaks_the_document(lines, commands):
    # Raises if a command crashes, and Document itself checks its invariants.
    app = run("\n".join(commands), lines)
    assert 0 <= app.doc.current_line <= len(app.doc.lines)
    assert app.doc.dirty or app.doc.lines == lines


@given(st.lists(ONE_LINE, min_size=1, max_size=5), EDITS.filter(lambda edit: edit not in ("UNDO", "REDO")))
def test_undo_restores_the_document(lines, edit):
    app = run(edit, lines)
    if app.doc.lines != lines:
        app.doc.undo()
        assert app.doc.lines == lines


@settings(max_examples=30)  # Each one writes a file
@given(st.lists(ONE_LINE), st.sampled_from(["\n", "\r\n"]))
def test_saving_and_loading_changes_nothing(tmp_path_factory, lines, line_break):
    path = tmp_path_factory.getbasetemp() / "round_trip.txt"
    file_system.save_and_overwrite(path, lines, line_break)
    assert file_system.read_file(path) == lines
    assert file_system.detect_line_break(path) == (line_break if lines else os.linesep)
