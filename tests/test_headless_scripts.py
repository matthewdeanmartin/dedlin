"""Run the sample scripts from an empty file, and check what they write."""

from pathlib import Path

import pytest

from tests.test_dsl import run

SCRIPTS = Path(__file__).parent / "sample_headless_scripts"


def run_script(name, lines=()):
    return run((SCRIPTS / name).read_text(encoding="utf-8"), lines)


def test_comments_and_blanks_do_nothing():
    app = run_script("degenerate.ed", ["a", "b"])
    assert app.doc.lines == ["a", "b"]
    assert app.exit_code == 0


def test_garbage_is_reported():
    app = run_script("invalid.ed")
    assert app.failures == 3
    assert app.exit_code == 1


def test_lorem_and_paging():
    app = run_script("lorem.ed")
    assert len(app.doc.lines) == 1000
    assert app.doc.current_line == 1000


def test_every_reordering_is_undone():
    app = run_script("randomize.ed", ["c", "a", "d", "b"])
    listings = [text for text in app.said if text in "abcd"]
    original, shuffled, undone, ordered, *_ = ("".join(listings[i : i + 4]) for i in range(0, len(listings), 4))
    assert original == undone == "cadb"
    assert sorted(shuffled) == list(ordered) == list("abcd")
    assert app.doc.lines == ["c", "a", "d", "b"]


@pytest.mark.parametrize(
    ("script", "expected"),
    [
        ("robo.ed", ["Cats", "Dogs", "Rabbits", "Fish"]),
        ("walrus_facts2.ed", ["# Walrus Fact 1", "# Walrus Fact 2", "# Walrus Fact 3"]),
    ],
)
def test_script_result(script, expected):
    assert run_script(script).doc.lines == expected


def test_insert_without_text_is_a_blank_line():
    heading, blank, fact = run_script("walrus_facts.ed").doc.lines
    assert (heading, blank) == ("# Walrus Facts", "")
    assert fact.startswith("Walruses are large")
    assert fact.endswith("called herds.")
