"""Derived values: computed in code, checked on entry."""

from types import SimpleNamespace

from ecrf import derive
from ecrf.schema import FieldDef, Source

SRC = Source(section="7", quote="measured at every visit in the clinic")


def _f(name, unit=None, cdash=None, type="decimal"):
    return FieldDef(name=name, type=type, unit=unit, cdash=cdash, source=SRC)


def test_formulas():
    d = {x.key: x for x in derive.compute({"weight": (80, "kg"), "height": (175, "cm"), "sbp": (120, "mmHg"),
                                           "dbp": (80, "mmHg"), "qt": (400, "ms"), "hr": (60, "beats/min"),
                                           "creat": (1.0, "mg/dL")}, birth_year=1976, sex="Male", year=2026)}
    assert d["bmi"].value == 26.1 and d["bmi"].unit == "kg/m2"
    assert d["bsa"].value == 1.97
    assert d["map"].value == 93.3 and d["pulse_pressure"].value == 40
    assert d["qtcf"].value == 400, "at 60 bpm RR is 1 s so QTcF equals QT"
    assert 85 <= d["egfr"].value <= 95, d["egfr"].value   # CKD-EPI 2021, male, 50, Scr 1.0 -> about 90
    # Units stated on the form are honoured.
    e = {x.key: x for x in derive.compute({"weight": (176.4, "lb"), "height": (1.75, "m")})}
    assert e["bmi"].value == 26.1
    # Nothing derivable: nothing returned.
    assert derive.compute({"weight": (80, "kg")}) == []
    # eGFR needs birth year and sex from the registration.
    assert not [x for x in derive.compute({"creat": (1.0, "mg/dL")}) if x.key == "egfr"]


def test_roles_match_by_code_then_name():
    assert derive.role_of(_f("Weight", cdash="WEIGHT"), derive.INPUTS) == "weight"
    assert derive.role_of(_f("Body weight at visit"), derive.INPUTS) == "weight"
    assert derive.role_of(_f("Body Mass Index"), derive.DERIVED) == "bmi"
    assert derive.role_of(_f("QTcF Interval", cdash="QTCF"), derive.DERIVED) == "qtcf"
    # The library files QTc and QTcB under the QTCF code; Bazett is not Fridericia.
    assert derive.role_of(_f("QTcB Interval", cdash="QTCF"), derive.DERIVED) is None
    assert derive.role_of(_f("QTc Interval", cdash="QTCF"), derive.DERIVED) is None
    assert derive.role_of(_f("QT Interval", cdash="QT"), derive.INPUTS) == "qt"
    assert derive.role_of(_f("Temperature"), derive.INPUTS) is None


def test_entered_bmi_must_agree_with_weight_and_height():
    fields = {"Weight": _f("Weight", "kg", "WEIGHT"), "Height": _f("Height", "cm", "HEIGHT"),
              "Body Mass Index": _f("Body Mass Index", "kg/m2", "BMI")}
    R = lambda n, v, rep=1: SimpleNamespace(field_name=n, value=v, repeat_num=rep)  # noqa: E731
    ok = derive.check(fields, [R("Weight", 80), R("Height", 175), R("Body Mass Index", 26.1)])
    assert ok == {}
    bad = derive.check(fields, [R("Weight", 80), R("Height", 175), R("Body Mass Index", 31)])
    assert bad == {"Body Mass Index#1": "BMI from weight 80, height 175 is 26.1, not 31"}
    # Without the inputs there is nothing to compare against.
    assert derive.check(fields, [R("Body Mass Index", 31)]) == {}
    # Repeats beyond the first are not used as inputs.
    assert derive.check(fields, [R("Weight", 80, 2), R("Height", 175), R("Body Mass Index", 31)]) == {}


def _reading(n, v, rep=1):
    return SimpleNamespace(field_name=n, value=v, repeat_num=rep)


def test_pressures_in_kpa_are_converted_before_the_formula():
    # Review: 16/10 kPa gave a MAP of 12 labelled mmHg, so a kPa MAP field got 1.6.
    d = {x.key: x for x in derive.compute({"sbp": (16, "kPa"), "dbp": (10, "kPa")})}
    assert d["map"].value == 90.0 and d["map"].unit == "mmHg"
    assert d["pulse_pressure"].value == 45.0
    map_kpa = _f("Mean Arterial Pressure", "kPa")
    assert derive.field_value("map", d["map"].value, map_kpa) == 11.99898
    fields = {"Systolic": _f("Systolic Blood Pressure", "kPa", "SYSBP"),
              "Diastolic": _f("Diastolic Blood Pressure", "kPa", "DIABP"), "MAP": map_kpa}
    assert derive.check(fields, [_reading("Systolic", 16), _reading("Diastolic", 10), _reading("MAP", 12)]) == {}
    assert "MAP#1" in derive.check(fields, [_reading("Systolic", 16), _reading("Diastolic", 10), _reading("MAP", 1.6)])


def test_an_integer_derived_field_is_checked_against_the_rounded_value():
    # Review: weight 80 kg and height 180 cm fill an integer BMI field with 25,
    # and the check compared that with 24.7 and refused it.
    fields = {"Weight": _f("Weight", "kg", "WEIGHT"), "Height": _f("Height", "cm", "HEIGHT"),
              "BMI": _f("BMI", "kg/m2", "BMI", type="integer")}
    assert derive.check(fields, [_reading("Weight", 80), _reading("Height", 180), _reading("BMI", 25)]) == {}
    assert derive.check(fields, [_reading("Weight", 80), _reading("Height", 180), _reading("BMI", 24)]) == {
        "BMI#1": "BMI from weight 80, height 180 is 25, not 24"}


def test_shared_cases_match_the_typescript_copy():
    """The same file is run by frontend/tests/derive.test.ts."""
    import json
    from pathlib import Path

    cases = json.loads((Path(__file__).resolve().parents[2] / "shared" / "derive-cases.json").read_text())
    for c in cases["compute"]:
        s = c.get("subject") or {}
        got = derive.compute({k: (v, u) for k, (v, u) in c["inputs"].items()},
                             s.get("birth_year"), s.get("sex"), c.get("year"))
        assert [{"key": d.key, "value": d.value, "unit": d.unit} for d in got] == c["expected"], c["name"]
    for c in cases["field_value"]:
        f = _f("x", c["unit"], type=c["type"])
        assert derive.field_value(c["key"], c["value"], f) == c["expected"], c["name"]
