# ruff: noqa: RUF001
"""ingest.normalise against an independently written expectation."""

import pytest
from ecrf_testkit import cases

from ecrf import ingest

pytestmark = pytest.mark.unit

ROWS = cases.load(__file__, "normalise.jsonl")


@pytest.mark.parametrize("case", ROWS, ids=cases.ids(ROWS))
def test_normalise(case):
    assert ingest.normalise(case["input"]) == case["expected"]


STABLE = [r for r in ROWS if "-\n" not in r["expected"]]


@pytest.mark.parametrize("case", STABLE, ids=cases.ids(STABLE))
def test_normalising_twice_changes_nothing(case):
    once = ingest.normalise(case["input"])
    assert ingest.normalise(once) == once


@pytest.mark.xfail(strict=True, reason="Finding: a line-end hyphen followed by spaces before the line break is "
                   "left in place on the first pass and joined on a second. Harmless while normalise is called "
                   "exactly once (ingest.load), which the project's invariants require.")
def test_normalise_is_idempotent_for_a_hyphen_followed_by_spaces():
    once = ingest.normalise("blood10-\n \tweek")
    assert ingest.normalise(once) == once


@pytest.mark.parametrize("case", ROWS[::5], ids=cases.ids(ROWS[::5]))
def test_output_has_no_forbidden_characters(case):
    out = ingest.normalise(case["input"])
    assert "\t" not in out and "  " not in out and "\n\n\n" not in out
    assert out == out.strip()
    assert not any(c in out for c in "‘’“”–—− •ﬁﬂ")


def test_text_hash_is_sha256_of_the_text():
    import hashlib
    assert ingest.text_hash("abc") == hashlib.sha256(b"abc").hexdigest()
    assert ingest.text_hash("abc") != ingest.text_hash("abd")


@pytest.mark.parametrize("rows,expected", [
    ([["a", "b"]], "| a | b |"),
    ([["a", None, "c"]], "| a |  | c |"),
    ([["two\nlines", " padded "]], "| two lines | padded |"),
    ([["h1", "h2"], ["1", "2"]], "| h1 | h2 |\n| 1 | 2 |"),
    ([], ""),
    ([[]], "|  |"),
])
def test_render_table(rows, expected):
    assert ingest.render_table(rows) == expected
