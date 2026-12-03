"""Units and limits the protocol states, read out of its text by code."""

import pytest
from ecrf_testkit import branch, builders

from ecrf import hints
from ecrf.ingest import Document

pytestmark = pytest.mark.unit


def fill(name, text, unit=None, kind="integer", **kw):
    kw.setdefault("issue", "missing")
    kw.setdefault("status", "flagged")
    return hints.fill(builders.field(name, kind, unit=unit, **kw), Document(text=text))


RANGE_TEXTS = [
    ("Systolic blood pressure must be between 90 and 180 mmHg at Screening.", 90, 180),
    ("Systolic blood pressure of 100 to 160 mmHg is required.", 100, 160),
    ("Systolic blood pressure 95-175 mmHg.", 95, 175),
    ("Systolic blood pressure from 110 to 150 mmHg.", 110, 150),
]


@pytest.mark.parametrize("text,lo,hi", RANGE_TEXTS)
def test_a_stated_range_is_read_and_clears_the_flag(text, lo, hi):
    f = fill("Systolic Blood Pressure", text, unit="mmHg")
    assert (f.min, f.max) == (lo, hi)
    assert f.suggested == ["min", "max"] and f.suggested_from == "protocol"
    assert f.issue == "none" and f.status == "draft"
    assert f.issue_note.startswith("Found in the protocol text: range") and text.rstrip(".") in f.issue_note


def test_the_library_unit_is_enough_to_read_a_number():
    f = fill("Systolic Blood Pressure", RANGE_TEXTS[0][0])
    assert (f.unit, f.min, f.max) == ("mmHg", 90, 180) and f.suggested == ["unit", "min", "max"]


def test_a_one_sided_limit_keeps_the_flag():
    f = fill("Six-minute walk distance", "Six-minute walk distance of at least 150 m is required.", unit="m")
    assert (f.min, f.max) == (150, None) and f.issue == "missing" and f.status == "flagged"
    assert "range 150 to …" in f.issue_note


def test_a_unit_in_brackets_is_learned_but_the_flag_stays():
    f = fill("Heart Rate", "Heart rate (bpm) is recorded at each visit.")
    assert f.unit == "beats/min" and f.suggested == ["unit"] and f.issue == "missing"


@pytest.mark.parametrize("text", [
    "Systolic blood pressure is measured at Week 4 to Week 8.",
    "Systolic blood pressure is described in sections 3 to 5.",
    "Systolic blood pressure after at least 5 minutes of rest.",
    "Systolic blood pressure, drawn 10 to 60 minutes after dosing.",
    "Nothing about the field at all.",
])
def test_numbers_without_the_fields_unit_are_never_limits(text):
    f = fill("Systolic Blood Pressure", text, unit="mmHg")
    assert (f.min, f.max) == (None, None) and f.suggested == [] and f.issue == "missing"


def test_no_known_unit_means_no_number_is_read():
    f = fill("Novel biomarker", "Novel biomarker must be between 5 and 50 at Screening.")
    assert (f.unit, f.min, f.max) == (None, None, None)


def test_the_widest_statement_wins():
    text = ("Eligible participants have systolic blood pressure between 140 and 159 mmHg. "
            "Other text here. Systolic blood pressure between 60 and 250 mmHg is considered plausible.")
    f = fill("Systolic Blood Pressure", text, unit="mmHg")
    assert (f.min, f.max) == (60, 250)


def test_only_the_first_statement_after_a_hit_is_read():
    text = "Systolic blood pressure between 90 and 180 mmHg and diastolic between 50 and 110 mmHg."
    f = fill("Systolic Blood Pressure", text, unit="mmHg")
    assert (f.min, f.max) == (90, 180)


@branch.gap("a limit found in the text is dropped when it would cross an existing one")
def test_a_found_bound_must_not_cross_an_existing_one():
    f = fill("Systolic Blood Pressure", RANGE_TEXTS[0][0], unit="mmHg", min=260)
    assert (f.min, f.max) == (260, None) and f.suggested == []


def test_existing_values_are_never_overwritten():
    f = fill("Systolic Blood Pressure", RANGE_TEXTS[0][0], unit="mmHg", min=70)
    assert (f.min, f.max, f.suggested) == (70, 180, ["max"])


@pytest.mark.parametrize("kind", ["text", "date", "boolean"])
def test_only_numeric_fields_are_searched(kind):
    before = builders.field("Systolic Blood Pressure", kind, issue="missing")
    assert hints.fill(before.model_copy(deep=True), Document(text=RANGE_TEXTS[0][0])) == before


@pytest.mark.parametrize("issue", ["conflicting", "ambiguous", "unsupported"])
def test_fields_with_other_issues_are_left_to_a_person(issue):
    before = builders.field("Systolic Blood Pressure", "integer", unit="mmHg", issue=issue)
    assert hints.fill(before.model_copy(deep=True), Document(text=RANGE_TEXTS[0][0])) == before


def test_a_complete_field_is_not_searched():
    before = builders.number("Systolic Blood Pressure", 60, 250, "mmHg", type="integer")
    assert hints.fill(before.model_copy(deep=True), Document(text=RANGE_TEXTS[0][0])) == before


@pytest.mark.parametrize("field,complete", [
    (builders.number("Weight", 2, 300, "kg"), True),
    (builders.number("Weight", None, 300, "kg"), False),
    (builders.number("Weight", 2, None, "kg"), False),
    (builders.number("Weight", 2, 300, None), False),
    (builders.number("Number of hospitalisations", 0, 50, None, type="integer"), True),
    (builders.number("Exacerbation count", 0, 50, None, type="integer"), True),
    (builders.choice(), True),
    (builders.field("Position", "choice"), False),
    (builders.text(), True), (builders.date(), True), (builders.boolean(), True),
])
def test_complete(field, complete):
    assert hints.complete(field) is complete


@pytest.mark.parametrize("raw,expected", [("bpm", "beats/min"), ("mmHg", "mmHg"), ("MMHG", "mmHg"), ("kg", "kg")])
def test_units_are_normalised(raw, expected):
    assert hints._norm_unit(raw) == expected


@pytest.mark.parametrize("text,value", [("5", 5.0), ("5.5", 5.5), ("5,5", 5.5), ("120", 120.0)])
def test_numbers_accept_a_decimal_comma(text, value):
    assert hints._num(text) == value


def test_search_records_the_sentence_as_evidence():
    found = hints.search(Document(text=RANGE_TEXTS[0][0]), builders.field("Systolic Blood Pressure"), "mmHg")
    assert (found.min, found.max) == (90, 180)
    assert RANGE_TEXTS[0][0].rstrip(".") in found.evidence["min"]
