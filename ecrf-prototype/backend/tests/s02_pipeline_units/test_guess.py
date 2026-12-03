"""Heuristic units and ranges: the last resort, always labelled a guess."""

import pytest
from ecrf_testkit import branch, builders

from ecrf import guess

pytestmark = pytest.mark.unit

BY_UNIT = [
    ("mmHg", 0, 300), ("mm Hg", 0, 300), ("MMHG", 0, 300), ("bpm", 20, 250), ("beats/min", 20, 250),
    ("beat/min", 20, 250), ("beats per minute", 20, 250), ("breaths/min", 4, 80), ("/min", 4, 80),
    ("C", 30, 45), ("°C", 30, 45), ("celsius", 30, 45), ("deg C", 30, 45), ("F", 86, 113), ("°F", 86, 113),
    ("fahrenheit", 86, 113), ("kg", 2, 300), ("lb", 4, 660), ("lbs", 4, 660), ("pounds", 4, 660), ("cm", 20, 250),
    ("m", 0, 1000), ("metres", 0, 1000), ("meter", 0, 1000), ("in", 8, 100), ("inches", 8, 100),
    ("kg/m2", 10, 80), ("kg/m^2", 10, 80),
]
BY_NAME_UNIT = [
    ("Systolic pressure", "mmHg"), ("Diastolic", "mmHg"), ("Seated BP", "mmHg"), ("Heart Rate", "beats/min"),
    ("Pulse", "beats/min"), ("Respiratory Rate", "breaths/min"), ("Temperature", "C"), ("Body Weight", "kg"),
    ("Standing Height", "cm"), ("Serum Creatinine", "mg/dL"), ("Age", "years"), ("Dose of study drug", "mg"),
    ("Urine output", "mL"), ("Duration of symptoms", "days"), ("Time since diagnosis", "days"),
]


@pytest.mark.parametrize("unit,lo,hi", BY_UNIT)
def test_range_follows_from_the_unit(unit, lo, hi):
    f = guess.fill(builders.field("Unnamed measurement", "decimal", unit=unit))
    assert (f.min, f.max) == (lo, hi)
    assert f.unit == unit and f.suggested == ["min", "max"] and f.suggested_from == "heuristic"
    assert f"the unit {unit}" in f.issue_note


@pytest.mark.parametrize("name,unit", BY_NAME_UNIT)
def test_unit_follows_from_the_name(name, unit):
    f = guess.fill(builders.field(name, "decimal"))
    assert f.unit == unit and "unit" in f.suggested and "the field name" in f.issue_note


@pytest.mark.parametrize("name,lo,hi", [("Age", 0, 120), ("Oxygen saturation", 0, 100), ("SpO2", 0, 100),
                                        ("Pain score", 0, 10), ("Borg dyspnoea", 0, 10), ("BMI", 10, 80),
                                        ("NYHA functional class", 1, 4)])
def test_range_follows_from_the_name(name, lo, hi):
    f = guess.fill(builders.field(name, "integer"))
    assert (f.min, f.max) == (lo, hi)


@pytest.mark.parametrize("kind", ["text", "date", "choice", "boolean"])
def test_only_numbers_are_guessed(kind):
    kw = {"choices": ["A", "B"]} if kind == "choice" else {}
    before = builders.field("Weight", kind, **kw)
    assert guess.fill(before.model_copy(deep=True)) == before


def test_nothing_to_go_on_changes_nothing():
    before = builders.field("Mystery quantity", "decimal")
    assert guess.fill(before.model_copy(deep=True)) == before


def test_a_complete_field_is_left_alone():
    before = builders.number("Weight", 40, 150, "kg")
    assert guess.fill(before.model_copy(deep=True)) == before


@branch.gap("a guessed range always flags the field for review")
def test_a_guess_always_flags_the_field():
    f = guess.fill(builders.field("Weight", "decimal"))
    assert f.issue == "missing" and f.status == "flagged"
    assert "educated guess" in f.issue_note and "Check it before approving" in f.issue_note


@pytest.mark.parametrize("status", ["approved", "rejected", "flagged"])
def test_a_decided_status_is_not_reopened(status):
    f = guess.fill(builders.field("Weight", "decimal", status=status))
    assert f.status == status


def test_an_existing_issue_is_kept():
    f = guess.fill(builders.field("Weight", "decimal", issue="conflicting", issue_note="Two units stated."))
    assert f.issue == "conflicting" and f.issue_note.startswith("Two units stated. ")


def test_only_the_missing_bound_is_filled():
    f = guess.fill(builders.field("Weight", "decimal", unit="kg", min=40))
    assert (f.min, f.max, f.suggested) == (40, 300, ["max"])
    f = guess.fill(builders.field("Weight", "decimal", unit="kg", max=150))
    assert (f.min, f.max, f.suggested) == (2, 150, ["min"])


@branch.gap("a guess is dropped when it would cross a limit the field already has")
def test_a_guess_never_crosses_an_existing_limit():
    f = guess.fill(builders.field("Weight", "decimal", unit="kg", min=500))
    assert f.max is None and f.suggested == []
    f = guess.fill(builders.field("Weight", "decimal", unit="kg", max=1))
    assert f.min is None and f.suggested == []


def test_an_unrecognised_unit_falls_back_to_the_name():
    f = guess.fill(builders.field("Weight", "decimal", unit="stone and pounds"))
    assert (f.min, f.max) == (2, 300) and f.unit == "stone and pounds"
    assert "the field name" in f.issue_note


def test_guess_adds_to_earlier_suggestions():
    f = guess.fill(builders.field("Weight", "decimal", unit="kg", min=30, suggested=["unit", "min"],
                                  suggested_from="library"))
    assert f.suggested == ["unit", "min", "max"] and f.suggested_from == "heuristic"


def test_tables_are_well_formed():
    import re
    for pattern, value in [*guess.BY_UNIT, *guess.BY_NAME]:
        re.compile(pattern)
        lo, hi = value
        assert lo < hi, pattern
    for pattern, unit in guess.UNIT_BY_NAME:
        re.compile(pattern)
        assert isinstance(unit, str) and unit
