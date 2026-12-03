"""What a single value may be, stated independently and checked for any input."""

import math
from datetime import date

import pytest
from ecrf_testkit import branch, builders
from hypothesis import given
from hypothesis import strategies as st

from ecrf import guess
from ecrf.api import data
from ecrf.auth import passwords
from ecrf.schema import DraftECRF, FieldDef

from . import strategies as gen

pytestmark = [pytest.mark.unit, pytest.mark.property]

INT = builders.field("Count", "integer")
DEC = builders.field("Level", "decimal")
DATE = builders.date()
BOOL = builders.boolean()
CHOICE = builders.choice("Position", ("Seated", "Supine", "Standing"))
TEXT = builders.text()


@given(st.sampled_from([INT, DEC, DATE, BOOL, CHOICE, TEXT]), st.sampled_from([None, ""]))
def test_a_blank_is_never_a_format_error(field, blank):
    assert data.validate(field, blank) is None


@given(st.integers(-10**9, 10**9))
def test_whole_numbers_are_valid_integers_however_typed(n):
    assert data.validate(INT, n) is None
    assert data.validate(INT, str(n)) is None
    assert data.validate(INT, float(n)) is None


@given(st.floats(allow_nan=False, allow_infinity=False, min_value=-1e9, max_value=1e9))
def test_an_integer_field_refuses_exactly_the_fractions(x):
    assert (data.validate(INT, x) is None) == (x == int(x))
    assert data.validate(DEC, x) is None


@given(st.sampled_from([float("nan"), float("inf"), float("-inf"), "nan", "inf", "-inf", "Infinity", "NaN"]),
       st.sampled_from([INT, DEC]))
def test_not_a_number_and_infinity_are_refused(x, field):
    assert data.validate(field, x) == "must be a number"


@given(st.booleans(), st.sampled_from([INT, DEC]))
def test_true_and_false_are_not_numbers(b, field):
    assert data.validate(field, b) == "must be a number"


@given(st.text(alphabet="abcxyz !?", min_size=1, max_size=10).filter(lambda s: s.strip() not in ("nan", "inf")),
       st.sampled_from([INT, DEC]))
def test_words_are_not_numbers(s, field):
    assert data.validate(field, s) == "must be a number"


@given(st.dates(min_value=date(1900, 1, 1), max_value=date(date.today().year + 1, 12, 31)))
def test_iso_dates_in_range_are_valid(d):
    assert data.validate(DATE, d.isoformat()) is None


@given(st.dates(max_value=date(1899, 12, 31), min_value=date(1000, 1, 1)))
def test_dates_before_1900_are_out_of_range(d):
    assert data.validate(DATE, d.isoformat()) == "date is out of range"


@given(st.dates(min_value=date(date.today().year + 2, 1, 1)))
def test_dates_far_in_the_future_are_out_of_range(d):
    assert data.validate(DATE, d.isoformat()) == "date is out of range"


@given(st.dates(min_value=date(1950, 1, 1), max_value=date(2025, 12, 31)),
       st.sampled_from(["%d/%m/%Y", "%m-%d-%Y", "%d %b %Y", "%Y/%m/%d", "%Y%m%dT"]))
def test_other_date_formats_are_refused(d, fmt):
    assert data.validate(DATE, d.strftime(fmt)) == "must be a date, YYYY-MM-DD"


@given(st.sampled_from(CHOICE.choices))
def test_listed_choices_are_valid(c):
    assert data.validate(CHOICE, c) is None


@given(st.text(max_size=12).filter(lambda s: s not in CHOICE.choices and s != ""))
def test_anything_else_is_not_a_choice(s):
    assert data.validate(CHOICE, s).startswith("must be one of: Seated, Supine, Standing")


@given(st.sampled_from(CHOICE.choices), st.sampled_from(["lower", "upper", "pad"]))
def test_choices_are_matched_exactly(c, how):
    changed = {"lower": c.lower(), "upper": c.upper(), "pad": f" {c}"}[how]
    assert data.validate(CHOICE, changed) is not None


@given(st.sampled_from(sorted((*data._TRUE, *data._FALSE))), st.sampled_from(["", " ", "upper", "title"]))
def test_every_accepted_spelling_of_yes_and_no(word, how):
    typed = word.upper() if how == "upper" else word.title() if how == "title" else word + how
    assert data.as_bool(typed) is (word in data._TRUE)
    assert data.validate(BOOL, typed) is None


@given(st.text(alphabet="abcdefg", min_size=1, max_size=6).filter(lambda s: s not in (*data._TRUE, *data._FALSE)))
def test_other_words_are_neither_yes_nor_no(word):
    assert data.as_bool(word) is None and data.validate(BOOL, word) == "must be yes or no"


@given(st.text(max_size=200))
def test_text_accepts_anything(s):
    assert data.validate(TEXT, s) is None


@given(gen.field_defs(), st.one_of(st.none(), st.text(max_size=20), st.integers(), st.floats(), st.booleans()))
def test_validate_never_raises_and_returns_a_message_or_nothing(field, value):
    out = data.validate(field, value)
    assert out is None or (isinstance(out, str) and out)


# ----------------------------------------------------------------- schema

@given(gen.field_defs())
def test_a_field_survives_a_json_round_trip(field):
    assert FieldDef.model_validate_json(field.model_dump_json()) == field


@given(st.lists(gen.visit_forms(), min_size=1, max_size=4, unique_by=lambda v: v.visit))
def test_a_draft_gives_every_field_a_distinct_id_within_its_visit(forms):
    d = builders.draft(forms)
    for form in d.forms:
        ids = [f.field_id for f in form.fields]
        assert all(ids) and len(set(ids)) == len(ids)
    assert DraftECRF.model_validate(d.model_dump()).model_dump() == d.model_dump()


# ------------------------------------------------------------------ guess

@given(gen.field_defs(types=("integer", "decimal")))
def test_a_guess_never_produces_an_empty_or_inverted_range(field):
    before = field.model_copy(deep=True)
    after = guess.fill(field)
    if after.min is not None and after.max is not None:
        assert after.min < after.max
    if before.min is not None:
        assert after.min == before.min
    if before.max is not None:
        assert after.max == before.max
    if before.unit is not None:
        assert after.unit == before.unit


@branch.gap("a guess always flags the field")
@given(gen.field_defs(types=("integer", "decimal")))
def test_a_guess_is_always_labelled(field):
    had = (field.unit, field.min, field.max)
    after = guess.fill(field)
    if (after.unit, after.min, after.max) != had:
        assert after.suggested and after.suggested_from == "heuristic"
        assert after.issue != "none" and "educated guess" in after.issue_note
    else:
        assert after.suggested == [] and after.suggested_from is None


@given(gen.field_defs(types=("text", "date", "choice", "boolean")))
def test_a_guess_never_touches_other_types(field):
    before = field.model_copy(deep=True)
    assert guess.fill(field) == before


@given(gen.field_defs(types=("integer", "decimal")))
def test_guessing_twice_changes_nothing_more(field):
    once = guess.fill(field).model_copy(deep=True)
    assert guess.fill(once.model_copy(deep=True)) == once


# -------------------------------------------------------------- passwords

@pytest.mark.slow
@given(st.text(min_size=1, max_size=40), st.text(min_size=1, max_size=40))
def test_only_the_right_password_verifies(password, other):
    from hypothesis import assume
    assume(password != other)
    h = passwords.hash_password(password)
    assert passwords.verify_password(password, h)
    assert not passwords.verify_password(other, h)
    assert password not in h


test_only_the_right_password_verifies = __import__("hypothesis").settings(max_examples=8)(
    test_only_the_right_password_verifies)


@given(st.text(max_size=60))
def test_a_malformed_hash_never_verifies_and_never_raises(junk):
    assert passwords.verify_password("anything", junk) is False


def test_the_same_password_hashes_differently_each_time():
    assert passwords.hash_password("demo1234") != passwords.hash_password("demo1234")


@given(st.floats(allow_nan=False, allow_infinity=False, min_value=-1e7, max_value=1e7))
def test_fmt_num_reads_back_as_the_same_number(x):
    assert math.isclose(float(data.fmt_num(x)), x, rel_tol=1e-9, abs_tol=1e-9)
