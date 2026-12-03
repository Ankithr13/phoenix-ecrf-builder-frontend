"""ecrf.derive.compute against the oracle table, and its field-level rules."""

import json
from pathlib import Path

import pytest
from ecrf_testkit import branch, builders, cases, oracles

from ecrf import derive

pytestmark = [pytest.mark.unit, pytest.mark.numeric]

ROWS = cases.load(__file__, "derived.jsonl")
STEP = {"bmi": 0.1, "bsa": 0.01, "map": 0.1, "pulse_pressure": 0.1, "qtcf": 1.0, "egfr": 1.0, "age_at_consent": 0.0}


def compute(case):
    values = {k: (v[0], v[1]) for k, v in case["inputs"].items()}
    return {d.key: d for d in derive.compute(values, case.get("birth_year"), case.get("sex"), case.get("year"))}


@pytest.mark.parametrize("case", ROWS, ids=cases.ids(ROWS))
def test_derived_values(case):
    got = compute(case)
    assert set(got) == set(case["expected"])
    for key, expected in case["expected"].items():
        if case["edge"]:
            assert got[key].value == pytest.approx(expected, abs=STEP[key] + 1e-9), key
        else:
            assert got[key].value == expected, key


def test_almost_every_case_is_exact():
    """Rounding boundaries are allowed one last digit; they must stay rare."""
    exact = sum(all(compute(c)[k].value == v for k, v in c["expected"].items()) for c in ROWS)
    assert exact / len(ROWS) > 0.97, f"only {exact} of {len(ROWS)} cases match the oracle exactly"


@pytest.mark.parametrize("case", ROWS[::40], ids=cases.ids(ROWS[::40]))
def test_units_and_inputs_are_reported(case):
    units = {"bmi": "kg/m2", "bsa": "m2", "map": "mmHg", "pulse_pressure": "mmHg", "qtcf": "ms",
             "egfr": "mL/min/1.73m2", "age_at_consent": "years"}
    for key, d in compute(case).items():
        assert d.unit == units[key]
        assert d.inputs and all(v is not None for v in d.inputs.values())
        assert key in derive.LABEL and key in derive.TOLERANCE


SHARED_FILE = Path(__file__).parents[3] / "shared" / "derive-cases.json"
SHARED = json.loads(SHARED_FILE.read_text(encoding="utf-8")) if SHARED_FILE.exists() else {"compute": []}


@pytest.mark.skipif(not SHARED["compute"], reason="Not on this branch: shared/derive-cases.json")
@pytest.mark.parametrize("case", SHARED["compute"], ids=lambda c: c["name"][:50])
def test_the_cases_shared_with_the_frontend_agree_with_the_oracle(case):
    """The frontend and backend both read shared/derive-cases.json. Its
    expected values were generated from the backend; this checks them
    against the independent formulas, so the file is not just self-consistent."""
    inputs = {k: tuple(v) for k, v in case["inputs"].items()}
    subject = case.get("subject") or {}
    ours = oracles.derived(inputs, subject.get("birth_year"), subject.get("sex"), case.get("year"))
    listed = {e["key"]: e["value"] for e in case["expected"]}
    assert set(ours) == set(listed)
    for key, value in listed.items():
        assert ours[key] == pytest.approx(value, abs=STEP[key] + 1e-9), key


# ------------------------------------------------------------ recognition

ROLES = [
    ("Weight", None, "weight"), ("Body Weight", None, "weight"), ("Anything", "WEIGHT", "weight"),
    ("Height", None, "height"), ("Body height (cm)", None, "height"),
    ("Systolic Blood Pressure", None, "sbp"), ("Seated systolic", None, "sbp"), ("X", "SYSBP", "sbp"),
    ("Diastolic Blood Pressure", None, "dbp"), ("X", "DIABP", "dbp"),
    ("Heart Rate", None, "hr"), ("Pulse", None, "hr"), ("X", "PULSE", "hr"), ("X", "EGHR", "hr"),
    ("QT Interval", None, "qt"), ("Uncorrected QT", None, "qt"), ("QT", None, "qt"),
    ("RR Interval", None, "rr"), ("Serum Creatinine", None, "creat"), ("Creatinine", None, "creat"),
    ("Year of birth", None, "birth_year"), ("Consent date", None, "consent_date"),
]
NOT_INPUTS = ["Pulse pressure", "QTc Interval", "QTcF Interval", "Weightlifting history", "Comments",
              "Respiratory Rate", "Date of Birth"]
DERIVED_ROLES = [
    ("BMI", None, "bmi"), ("Body Mass Index", None, "bmi"), ("X", "BMI", "bmi"), ("BSA", None, "bsa"),
    ("Body surface area", None, "bsa"), ("Mean arterial pressure", None, "map"), ("MAP", None, "map"),
    ("Pulse pressure", None, "pulse_pressure"), ("QTcF Interval", None, "qtcf"), ("QTc (Fridericia)", None, "qtcf"),
    ("eGFR", None, "egfr"), ("Estimated glomerular filtration rate", None, "egfr"), ("X", "EGFR", "egfr"),
    ("Age at consent", None, "age_at_consent"),
]
NOT_DERIVED = ["QTc Interval", "QTcB Interval", "Weight", "Roadmap", "Age", "Systolic Blood Pressure"]


@pytest.mark.parametrize("name,code,role", ROLES)
def test_input_recognition(name, code, role):
    assert derive.role_of(builders.field(name, "decimal", cdash=code), derive.INPUTS) == role


@branch.gap("a field named Pulse pressure is not read as a heart rate, and a derived field may be in another unit")
@pytest.mark.parametrize("name", NOT_INPUTS)
def test_names_that_are_not_inputs(name):
    assert derive.role_of(builders.field(name, "decimal"), derive.INPUTS) is None


@pytest.mark.parametrize("name,code,role", DERIVED_ROLES)
def test_derived_recognition(name, code, role):
    assert derive.role_of(builders.field(name, "decimal", cdash=code), derive.DERIVED) == role


@pytest.mark.parametrize("name", NOT_DERIVED)
def test_names_that_are_not_derived(name):
    assert derive.role_of(builders.field(name, "decimal"), derive.DERIVED) is None


def test_the_qtcf_code_alone_does_not_make_a_field_qtcf():
    # The library maps plain "QTc" onto the QTCF code; Bazett's value must not be checked as Fridericia's.
    assert derive.role_of(builders.field("QTcB Interval", "integer", cdash="QTCF"), derive.DERIVED) is None


def test_a_code_wins_over_a_name():
    assert derive.role_of(builders.field("Height", "decimal", cdash="WEIGHT"), derive.INPUTS) == "weight"


# -------------------------------------------------------------- field value

@branch.skip_unless(branch.has(derive, "field_value"), "derive.field_value")
@pytest.mark.parametrize("key,value,kind,unit,expected", [
    ("bmi", 24.7, "decimal", "kg/m2", 24.7), ("bmi", 24.7, "integer", "kg/m2", 25), ("bmi", 24.5, "integer", None, 25),
    ("qtcf", 431.0, "integer", "ms", 431), ("qtcf", 431.0, "decimal", "s", 0.431), ("qtcf", 431.0, "decimal", "sec", 0.431),
    ("map", 93.3, "decimal", "mmHg", 93.3), ("map", 93.3, "decimal", "kPa", 12.438943), ("map", 93.3, "integer", "kPa", 12),
    ("pulse_pressure", 40.0, "decimal", "kpa", 5.33288), ("egfr", 92.0, "integer", "mL/min/1.73m2", 92),
    ("qtcf", 431.0, "integer", "furlongs", None), ("map", 93.3, "decimal", "psi", None),
])
def test_field_value(key, value, kind, unit, expected):
    assert derive.field_value(key, value, builders.field("F", kind, unit=unit)) == expected


@pytest.mark.parametrize("value,kind,expected", [
    (70, "integer", 70.0), ("70.5", "decimal", 70.5), (None, "decimal", None), ("", "decimal", None),
    ("abc", "decimal", None), ("2026-01-05", "date", 2026.0), ("1970-06-15", "date", 1970.0), ("x", "date", None),
    ("yes", "boolean", None), ("free text", "text", None),
])
def test_input_value(value, kind, expected):
    assert derive.input_value(builders.field("F", kind), value) == expected


class Reading:
    def __init__(self, field_name, value, repeat_num=1):
        self.field_name, self.value, self.repeat_num = field_name, value, repeat_num


FIELDS = {f.name: f for f in [
    builders.number("Weight", 2, 300, "kg"), builders.number("Height", 50, 250, "cm"),
    builders.number("BMI", 10, 80, "kg/m2"), builders.number("BSA", 0, 4, "m2"),
    builders.number("Systolic Blood Pressure", 60, 250, "mmHg", type="integer"),
    builders.number("Diastolic Blood Pressure", 30, 150, "mmHg", type="integer"),
    builders.number("Mean arterial pressure", 30, 200, "mmHg"), builders.number("Pulse pressure", 0, 150, "mmHg"),
    builders.number("QT Interval", 200, 700, "ms", type="integer"), builders.number("Heart Rate", 30, 220, "beats/min", type="integer"),
    builders.number("QTcF Interval", 250, 700, "ms", type="integer"),
]}
CONSISTENT = [Reading("Weight", 80), Reading("Height", 180), Reading("BMI", 24.7), Reading("BSA", 2.0),
              Reading("Systolic Blood Pressure", 120), Reading("Diastolic Blood Pressure", 80),
              Reading("Mean arterial pressure", 93.3), Reading("Pulse pressure", 40),
              Reading("QT Interval", 400), Reading("Heart Rate", 60), Reading("QTcF Interval", 400)]


@branch.gap("a field named Pulse pressure is not read as a heart rate, and a derived field may be in another unit")
def test_a_consistent_visit_has_no_errors():
    assert derive.check(FIELDS, CONSISTENT) == {}


@branch.gap("a field named Pulse pressure is not read as a heart rate, and a derived field may be in another unit")
@pytest.mark.parametrize("name,wrong,label", [("BMI", 30.0, "BMI"), ("BSA", 2.5, "BSA"),
                                              ("Mean arterial pressure", 100, "Mean arterial pressure"),
                                              ("Pulse pressure", 45, "Pulse pressure"), ("QTcF Interval", 430, "QTcF")])
def test_each_wrong_derived_value_is_named(name, wrong, label):
    readings = [Reading(r.field_name, wrong if r.field_name == name else r.value) for r in CONSISTENT]
    errors = derive.check(FIELDS, readings)
    assert list(errors) == [f"{name}#1"]
    assert errors[f"{name}#1"].startswith(f"{label} from ") and f"not {wrong:g}" in errors[f"{name}#1"]


@branch.gap("a field named Pulse pressure is not read as a heart rate, and a derived field may be in another unit")
@pytest.mark.parametrize("name,key", [("BMI", "bmi"), ("BSA", "bsa"), ("Mean arterial pressure", "map"),
                                      ("Pulse pressure", "pulse_pressure"), ("QTcF Interval", "qtcf")])
def test_the_tolerance_is_inclusive(name, key):
    base = next(r.value for r in CONSISTENT if r.field_name == name)
    for sign in (-1, 1):
        at_limit = [Reading(r.field_name, base + sign * derive.TOLERANCE[key] if r.field_name == name else r.value)
                    for r in CONSISTENT]
        assert derive.check(FIELDS, at_limit) == {}
        beyond = [Reading(r.field_name, base + sign * (derive.TOLERANCE[key] + 0.11) if r.field_name == name else r.value)
                  for r in CONSISTENT]
        if FIELDS[name].type != "integer" or derive.TOLERANCE[key] + 0.11 >= 1:
            assert f"{name}#1" in derive.check(FIELDS, beyond)


@branch.gap("a field named Pulse pressure is not read as a heart rate, and a derived field may be in another unit")
def test_only_the_first_repeat_is_checked():
    readings = [*CONSISTENT, Reading("BMI", 99.0, repeat_num=2)]
    assert derive.check(FIELDS, readings) == {}


@branch.gap("a field named Pulse pressure is not read as a heart rate, and a derived field may be in another unit")
def test_unknown_fields_and_blank_values_are_ignored():
    readings = [*CONSISTENT, Reading("Not on the form", 5), Reading("BMI", None, 3), Reading("BSA", "")]
    assert derive.check(FIELDS, [r for r in readings if not (r.field_name == "BSA" and r.value == 2.0)]) == {}


@branch.gap("a field named Pulse pressure is not read as a heart rate, and a derived field may be in another unit")
def test_a_derived_field_in_an_unknown_unit_is_not_refused():
    fields = dict(FIELDS)
    fields["QTcF Interval"] = builders.number("QTcF Interval", 0, 10, "furlongs")
    readings = [Reading(r.field_name, 123 if r.field_name == "QTcF Interval" else r.value) for r in CONSISTENT]
    assert derive.check(fields, readings) == {}


def test_nothing_derived_entered_means_nothing_to_check():
    assert derive.check(FIELDS, [Reading("Weight", 80), Reading("Height", 180)]) == {}
