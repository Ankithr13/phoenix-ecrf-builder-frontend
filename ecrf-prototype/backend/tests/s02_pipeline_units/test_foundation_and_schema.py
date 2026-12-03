"""The Foundation form placed by code, and the output contract."""

import pytest
from ecrf_testkit import builders, cases
from pydantic import ValidationError

from ecrf import foundation, schema
from ecrf.schema import DraftECRF, FieldDef, Source, VisitForm

pytestmark = pytest.mark.unit

IDS = cases.load(__file__, "field_ids.jsonl")


@pytest.mark.parametrize("case", IDS, ids=cases.ids(IDS))
def test_field_id(case):
    assert schema.make_field_id(case["visit"], case["name"]) == case["field_id"]


def test_field_ids_separate_visit_from_name():
    assert schema.make_field_id("ab", "c") != schema.make_field_id("a", "bc")
    assert len(schema.make_field_id("Screening", "Weight")) == 16


EXPECTED = [
    ("Informed consent obtained", "boolean", "DSDECOD"), ("Consent date", "date", "RFICDTC"),
    ("Consent version", "text", None), ("Year of birth", "integer", "BRTHDTC"), ("Age at consent", "integer", None),
    ("Sex", "choice", "SEX"), ("Race", "choice", "RACE"), ("Ethnicity", "choice", "ETHNIC"),
    ("Height", "decimal", "VSORRES/HEIGHT"), ("Weight", "decimal", "VSORRES/WEIGHT"), ("BMI", "decimal", "BMI"),
    ("Eligible", "boolean", "IEYN"),
]


def test_foundation_form_is_exactly_the_twelve_fields():
    form = foundation.form()
    assert form.visit == form.form == "Foundation"
    assert [(f.name, f.type, f.cdash) for f in form.fields] == EXPECTED


@pytest.mark.parametrize("index", range(len(EXPECTED)))
def test_foundation_fields_are_marked_and_unchecked(index):
    f = foundation.form().fields[index]
    assert f.origin == "foundation" and f.verdict == "unchecked" and f.required and f.collected
    assert f.source.section == "foundation"
    if f.type == "choice":
        assert f.choices and len(f.choices) >= 2


def test_foundation_ranges_come_from_the_library():
    by = {f.name: f for f in foundation.form().fields}
    assert (by["Height"].unit, by["Height"].min, by["Height"].max) == ("cm", 50, 250)
    assert (by["Weight"].unit, by["Weight"].min, by["Weight"].max) == ("kg", 2, 300)
    assert (by["BMI"].unit, by["BMI"].min, by["BMI"].max) == ("kg/m2", 10, 80)
    assert by["Year of birth"].min == 1900 and by["Age at consent"].unit == "years"


def test_each_call_returns_a_fresh_copy():
    a, b = foundation.form(), foundation.form()
    a.fields[0].name = "changed"
    assert b.fields[0].name == "Informed consent obtained"


def test_only_race_and_ethnicity_are_optional():
    assert foundation.OPTIONAL == ("Race", "Ethnicity")


def test_visit_date_allows_not_done():
    f = foundation.visit_date()
    assert (f.name, f.type, f.cdash, f.allow_not_done, f.origin) == ("Visit date", "date", "SVSTDTC", True, "foundation")


# ---------------------------------------------------------------- schema

@pytest.mark.parametrize("quote", ["", "short", "x" * 19])
def test_a_quote_needs_twenty_characters(quote):
    with pytest.raises(ValidationError):
        Source(section="1", quote=quote)


def test_a_twenty_character_quote_is_enough():
    assert Source(section="1", quote="x" * 20).quote == "x" * 20


@pytest.mark.parametrize("kind", ["integer", "decimal", "text", "date", "choice", "boolean"])
def test_every_field_type_is_accepted(kind):
    assert builders.field("F", kind).type == kind


@pytest.mark.parametrize("bad", [{"type": "number"}, {"type": ""}, {"issue": "wrong"}, {"status": "locked"},
                                 {"verdict": "maybe"}, {"origin": "human"}, {"suggested_from": "model"},
                                 {"repeats": "many"}, {"min": "low"}, {"choices": "A,B"}])
def test_invalid_field_values_are_refused(bad):
    kw = {"name": "F", "type": "integer", "source": builders.source(), **bad}
    with pytest.raises(ValidationError):
        FieldDef(**kw)


def test_field_defaults():
    f = builders.field()
    assert (f.required, f.repeats, f.issue, f.status, f.verdict, f.origin, f.collected) == (
        True, 1, "none", "draft", "unchecked", "model", True)
    assert (f.allow_not_done, f.allow_not_applicable, f.allow_unknown) == (False, False, False)
    assert f.suggested == [] and f.suggested_from is None and f.field_id == ""


def test_suggested_lists_are_not_shared_between_fields():
    a, b = builders.field(), builders.field()
    a.suggested.append("unit")
    assert b.suggested == []


def test_a_draft_assigns_ids_and_keeps_existing_ones():
    kept = builders.field("Kept", field_id="feedfacefeedface")
    d = builders.draft([VisitForm(visit="Day 1", fields=[kept, builders.field("New")])])
    assert d.forms[0].fields[0].field_id == "feedfacefeedface"
    assert d.forms[0].fields[1].field_id == schema.make_field_id("Day 1", "New")


def test_a_draft_turns_on_not_done_for_visit_dates_from_older_forms():
    old = foundation.visit_date()
    old.allow_not_done = False
    model_field = builders.field("Visit date", "date", cdash="SVSTDTC")
    d = builders.draft([VisitForm(visit="Day 1", fields=[old, model_field])])
    assert d.forms[0].fields[0].allow_not_done is True
    assert d.forms[0].fields[1].allow_not_done is False, "only the field placed by code"


def test_draft_round_trips_through_json():
    d = builders.random_draft(7)
    assert DraftECRF.model_validate_json(d.model_dump_json()).model_dump() == d.model_dump()


PIPELINE_ONLY = ("status", "verdict", "match_score", "cdash", "domain", "suggested", "suggested_from", "field_id",
                 "origin", "collected", "allow_not_done", "allow_not_applicable", "allow_unknown")


def _model_field():
    """The schema of one field as the model is asked to write it."""
    return schema.model_field_schema()["properties"]["fields"]["items"]


@pytest.mark.parametrize("name", PIPELINE_ONLY)
def test_the_model_is_never_offered_pipeline_fields(name):
    assert name not in _model_field()["properties"]


def test_model_schema_offers_what_the_model_must_supply():
    item = _model_field()
    assert {"name", "type", "source"} <= set(item["properties"])
    assert {"name", "type", "source"} <= set(item.get("required", []))
    assert schema.model_field_schema()["required"] == ["visit", "fields"]


@pytest.mark.parametrize("make", [schema.model_visits_schema, schema.model_plan_schema, schema.model_form_schema])
def test_model_schemas_are_objects(make):
    s = make()
    assert s["type"] == "object" and s["properties"]
