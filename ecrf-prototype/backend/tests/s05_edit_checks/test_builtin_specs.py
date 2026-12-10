"""Which built-in checks a form receives when it is locked."""

from collections import Counter

import pytest
from ecrf_testkit import builders

from ecrf import foundation
from ecrf.checks import builtin, engine
from ecrf.schema import VisitForm

pytestmark = pytest.mark.unit


def visit(name, *fields):
    return VisitForm(visit=name, fields=[foundation.visit_date(), *fields])


def specs(*forms, with_foundation=True):
    all_forms = [foundation.form(), *forms] if with_foundation else list(forms)
    draft = builders.draft(all_forms)
    return draft, builtin.specs(draft)


def codes(found):
    return Counter(s.code for s in found)


def test_the_foundation_form_alone():
    _, found = specs()
    c = codes(found)
    assert c["EC-001"] == 1 and c["EC-002"] == 1 and c["EC-004"] == 1
    assert c["EC-003"] == 0, "no visit date to compare the consent date with"
    assert c["EC-005"] == 0 and c["EC-007"] == 0
    assert c["EC-006"] == 4, "year of birth, height, weight and BMI have limits"
    assert c["REQ"] == 11, "twelve required fields, less year of birth which EC-001 covers"
    assert c["FMT"] == 6, "one date, two integers and three decimals"


def test_every_spec_is_well_formed():
    _, found = specs(visit("Screening", *builders.vitals()), visit("Week 4", *builders.labs()))
    for s in found:
        assert s.type in engine.TYPES and s.message and s.field_ids
        assert s.severity == ("hard" if s.code == "FMT" else "soft")
        assert s.code in builtin.OWNERS or s.code in ("REQ", "FMT")
        operators = getattr(engine, "OPERATORS", {})
        if s.type in operators and "op" in s.logic:
            assert s.logic["op"] in operators[s.type]


def test_only_format_checks_are_hard():
    _, found = specs(visit("Screening", *builders.vitals()))
    assert {s.type for s in found if s.severity == "hard"} == {"format"}


def test_each_visit_gets_a_visit_date_check_and_the_first_one_anchors_consent():
    draft, found = specs(visit("Screening"), visit("Day 1"), visit("Week 4"))
    ec5 = [s for s in found if s.code == "EC-005"]
    assert [s.form for s in ec5] == ["Screening", "Day 1", "Week 4"]
    ec3 = [s for s in found if s.code == "EC-003"]
    assert len(ec3) == 1
    first_visit_date = draft.forms[1].fields[0].field_id
    assert ec3[0].logic["b"] == first_visit_date and ec3[0].logic["op"] == "on_or_before"


def test_a_visit_date_is_not_also_given_a_plain_required_check():
    draft, found = specs(visit("Screening"))
    date_id = draft.forms[1].fields[0].field_id
    about_date = [s.code for s in found if s.field_ids == [date_id]]
    assert sorted(about_date) == ["EC-005", "FMT"]


@pytest.mark.parametrize("lo,hi,text", [(60, 250, "60 to 250"), (None, 250, "… to 250"), (60, None, "60 to …"),
                                        (1.1, 44.4, "1.1 to 44.4")])
def test_range_check_carries_the_limits_and_says_them(lo, hi, text):
    f = builders.number("Systolic Blood Pressure", lo, hi, "mmHg")
    _, found = specs(visit("Screening", f))
    s = next(s for s in found if s.code == "EC-006" and s.form == "Screening")
    assert s.logic == {"min": lo, "max": hi} and text in s.message and "Systolic Blood Pressure" in s.message


def test_no_limits_no_range_check():
    _, found = specs(visit("Screening", builders.number("Score", None, None, None)))
    assert not [s for s in found if s.code == "EC-006" and s.form == "Screening"]


@pytest.mark.parametrize("sbp_kw,dbp_kw", [
    ({"cdash": "SYSBP"}, {"cdash": "DIABP"}),
    ({}, {}),                                    # by name
    ({"cdash": "SYSBP"}, {}),
])
def test_dbp_below_sbp_binds_by_code_or_name(sbp_kw, dbp_kw):
    sbp = builders.number("Systolic Blood Pressure", 60, 250, "mmHg", type="integer", **sbp_kw)
    dbp = builders.number("Diastolic Blood Pressure", 30, 150, "mmHg", type="integer", **dbp_kw)
    draft, found = specs(visit("Screening", sbp, dbp))
    s = next(s for s in found if s.code == "EC-007")
    ids = {f.name: f.field_id for f in draft.forms[1].fields}
    assert s.logic == {"a": ids["Diastolic Blood Pressure"], "b": ids["Systolic Blood Pressure"], "op": "<"}
    assert s.form == "Screening" and s.type == "cross_field"


def test_one_pressure_alone_gets_no_comparison():
    _, found = specs(visit("Screening", builders.number("Systolic Blood Pressure", 60, 250, "mmHg")))
    assert codes(found)["EC-007"] == 0


def test_the_comparison_is_per_visit():
    def pair():
        return (builders.number("Systolic Blood Pressure", 60, 250, "mmHg"),
                builders.number("Diastolic Blood Pressure", 30, 150, "mmHg"))
    _, found = specs(visit("Screening", *pair()), visit("Day 1", *pair()), visit("Week 4"))
    assert [s.form for s in found if s.code == "EC-007"] == ["Screening", "Day 1"]


def test_adverse_event_dates():
    start, end = builders.date("AE Start Date", cdash="AESTDTC"), builders.date("AE End Date", cdash="AEENDTC")
    draft, found = specs(visit("Day 1", start, end))
    s = next(s for s in found if s.code == "EC-008")
    ids = {f.name: f.field_id for f in draft.forms[1].fields}
    assert s.logic == {"a": ids["AE End Date"], "b": ids["AE Start Date"], "op": "on_or_after"}


def test_concomitant_medication_dates_by_name():
    start, stop = builders.date("Concomitant medication start"), builders.date("Concomitant medication stop date")
    _, found = specs(visit("Day 1", start, stop))
    assert codes(found)["EC-010"] == 1 and codes(found)["EC-008"] == 0


def test_serious_event_needs_a_criterion_field_to_exist():
    serious = builders.choice("Serious", ("Yes", "No"), cdash="AESER")
    _, without = specs(visit("Day 1", serious))
    assert codes(without)["EC-009"] == 0
    death = builders.choice("Results in death", ("Yes", "No"), cdash="AESDTH")
    hosp = builders.choice("Hospitalisation", ("Yes", "No"), cdash="AESHOSP")
    draft, found = specs(visit("Day 1", serious, death, hosp))
    s = next(s for s in found if s.code == "EC-009")
    ids = {f.name: f.field_id for f in draft.forms[1].fields}
    assert s.logic == {"if_field": ids["Serious"], "equals": "Yes",
                       "then_any": [ids["Results in death"], ids["Hospitalisation"]]}


def test_completion_status_needs_date_and_reason():
    status = builders.choice("Completion status", ("Completed", "Discontinued"))
    when, why = builders.date("Completion date"), builders.text("Reason for discontinuation")
    draft, found = specs(visit("End of Study", status, when, why))
    s = next(s for s in found if s.code == "EC-012")
    ids = {f.name: f.field_id for f in draft.forms[1].fields}
    assert s.logic == {"if_field": ids["Completion status"],
                       "then_required": [ids["Completion date"], ids["Reason for discontinuation"]]}
    _, partial = specs(visit("End of Study", status, when))
    assert codes(partial)["EC-012"] == 0


@pytest.mark.parametrize("kw", [{"status": "rejected"}, {"collected": False}])
def test_rejected_and_uncollected_fields_get_no_checks(kw):
    f = builders.number("Systolic Blood Pressure", 60, 250, "mmHg", **kw)
    draft, found = specs(visit("Screening", f))
    fid = next(x.field_id for x in draft.forms[1].fields if x.name == f.name)
    assert not [s for s in found if fid in s.field_ids]


def test_optional_fields_get_no_required_check_but_keep_format():
    f = builders.date("AE Start Date", required=False)
    draft, found = specs(visit("Day 1", f))
    fid = next(x.field_id for x in draft.forms[1].fields if x.name == f.name)
    assert [s.code for s in found if s.field_ids == [fid]] == ["FMT"]


@pytest.mark.parametrize("kind,has_format", [("integer", True), ("decimal", True), ("date", True), ("text", False),
                                             ("choice", False), ("boolean", False)])
def test_format_checks_follow_the_type(kind, has_format):
    kw = {"choices": ["A", "B"]} if kind == "choice" else {}
    f = builders.field("Thing", kind, **kw)
    draft, found = specs(visit("Screening", f))
    fid = next(x.field_id for x in draft.forms[1].fields if x.name == "Thing")
    fmt = [s for s in found if s.code == "FMT" and s.field_ids == [fid]]
    assert bool(fmt) == has_format
    if fmt:
        assert fmt[0].logic == {"kind": kind} and fmt[0].message == f"Thing must be a valid {kind}."


def test_without_a_foundation_form_the_study_level_checks_are_absent():
    _, found = specs(visit("Screening", *builders.vitals()), with_foundation=False)
    c = codes(found)
    assert c["EC-001"] == c["EC-002"] == c["EC-003"] == c["EC-004"] == 0
    assert c["EC-005"] == 1


@pytest.mark.parametrize("seed", range(30))
def test_any_form_yields_checks_that_only_name_its_own_fields(seed):
    draft = builders.random_draft(seed)
    ids = {f.field_id for form in draft.forms for f in form.fields}
    found = builtin.specs(draft)
    for s in found:
        assert set(s.field_ids) <= ids
        for key in ("a", "b", "if_field"):
            if key in s.logic:
                assert s.logic[key] in ids
    assert len({(s.code, tuple(s.field_ids), s.form) for s in found}) == len(found), "no duplicate checks"


def test_owner_table_covers_every_numbered_check_but_ec011():
    assert sorted(builtin.OWNERS) == [f"EC-{n:03d}" for n in range(1, 13) if n != 11] + ["XF-001", "XF-002"]
    assert builtin.DEFAULT_OWNER == "DM"
