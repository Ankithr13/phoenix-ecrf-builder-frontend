"""CDASH matching and enrichment against the library file itself."""

import pytest
import yaml
from ecrf_testkit import branch, builders, cases

from ecrf import cdash
from ecrf.config import config

pytestmark = pytest.mark.unit

ROWS = cases.load(__file__, "cdash_names.jsonl")


@pytest.fixture(scope="module")
def library():
    with open(config.data_dir / "cdash_library.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)["domains"]


@pytest.mark.parametrize("case", ROWS, ids=cases.ids(ROWS, "variant", "name"))
def test_every_name_and_alias_matches_its_own_entry(case):
    hit = cdash.match(case["name"])
    assert hit is not None, case["name"]
    domain, entry = hit
    assert (domain, entry.get("cdash")) == (case["domain"], case["cdash"])


@pytest.mark.parametrize("name", ["Completely Unknown Thing", "zzzz", "Favourite colour", "Shoe size (EU)", "qwerty"])
def test_unknown_names_do_not_match(name):
    assert cdash.match(name) is None


def test_a_higher_bar_matches_less():
    assert cdash.match("Systolic BP reading") is not None or cdash.match("Systolic BP reading", 100) is None
    assert cdash.match("zz systolic zz", min_score=101) is None


def test_library_shape(library):
    assert len(library) >= 5
    for dom, d in library.items():
        assert dom.isupper() and "label" in d and d["fields"], dom
        for e in d["fields"]:
            assert e["name"] and e.get("type") in ("integer", "decimal", "text", "date", "choice", "boolean"), e
            if e.get("type") == "choice":
                assert e.get("choices"), f"{e['name']} is a choice with no codelist"
            for lo, hi in (("min", "max"), ("suggest_min", "suggest_max")):
                if e.get(lo) is not None and e.get(hi) is not None:
                    assert e[lo] < e[hi], e["name"]
            assert not ("min" in e and "suggest_min" in e), f"{e['name']} has both a client range and a suggested one"


def test_codes_are_unique_within_a_domain(library):
    for dom, d in library.items():
        codes = [e["cdash"] for e in d["fields"] if e.get("cdash")]
        assert len(codes) == len(set(codes)), dom


@pytest.mark.parametrize("name,code,domain,unit,lo,hi", [
    ("Systolic Blood Pressure", "SYSBP", "VS", "mmHg", 60, 260),
    ("Heart Rate", "PULSE", "VS", "beats/min", 20, 250),
    ("Weight", "WEIGHT", "VS", "kg", 2, 300),
])
def test_enrich_fills_every_gap_and_records_it(name, code, domain, unit, lo, hi):
    f = cdash.enrich(builders.field(name, "integer", issue="missing"))
    assert (f.cdash, f.domain, f.unit, f.min, f.max) == (code, domain, unit, lo, hi)
    assert f.suggested == ["unit", "min", "max"] and f.suggested_from == "library"
    assert f"({code})" in f.issue_note and f"range {lo} to {hi}" in f.issue_note and f"unit {unit}" in f.issue_note
    assert "The protocol does not state this" in f.issue_note


def test_enrich_never_overwrites_what_the_protocol_gave():
    f = cdash.enrich(builders.field("Systolic Blood Pressure", "integer", unit="mmHg", min=90, max=180))
    assert (f.min, f.max, f.unit) == (90, 180, "mmHg")
    assert f.suggested == [] and f.suggested_from is None and f.cdash == "SYSBP"


def test_enrich_fills_only_the_missing_side():
    f = cdash.enrich(builders.field("Systolic Blood Pressure", "integer", unit="mmHg", min=90))
    assert (f.min, f.max, f.suggested) == (90, 260, ["max"])


@branch.gap("library limits are converted into the unit the field states")
def test_enrich_converts_the_library_range_into_the_fields_unit():
    f = cdash.enrich(builders.field("Weight", "decimal", unit="lb"))
    assert f.unit == "lb" and f.suggested == ["min", "max"]
    assert f.min == pytest.approx(2 / 0.45359237, abs=0.05) and f.max == pytest.approx(300 / 0.45359237, abs=0.05)


def test_enrich_leaves_an_unknown_field_alone():
    before = builders.field("Completely Unknown Thing", "integer")
    after = cdash.enrich(before.model_copy(deep=True))
    assert after == before


def test_enrich_writes_no_note_when_nothing_was_missing():
    f = cdash.enrich(builders.field("Systolic Blood Pressure", "integer"))
    assert f.issue == "none" and f.issue_note is None and f.suggested


def test_enrich_appends_to_an_existing_note():
    f = cdash.enrich(builders.field("Heart Rate", "integer", issue="missing", issue_note="No unit stated."))
    assert f.issue_note.startswith("No unit stated. Suggested from the CDASH library")


@branch.gap("library suggestions are added to those the text search made")
def test_enrich_adds_to_what_the_text_search_filled():
    f = builders.field("Systolic Blood Pressure", "integer", unit="mmHg", min=90, suggested=["min"],
                       suggested_from="protocol")
    out = cdash.enrich(f)
    assert out.suggested == ["min", "max"] and out.suggested_from == "library"


def test_choice_field_gets_the_codelist(library):
    entry = next(e for d in library.values() for e in d["fields"] if e.get("choices"))
    f = cdash.enrich(builders.field(entry["name"], "choice"))
    assert f.choices == entry["choices"] and "choices" in f.suggested


@branch.gap("enriching twice records the suggestions once")
def test_enrichment_is_stable_when_repeated():
    once = cdash.enrich(builders.field("Heart Rate", "integer"))
    twice = cdash.enrich(once.model_copy(deep=True))
    assert twice.model_dump() == once.model_dump()


def test_suggestions_for_a_form_are_a_list():
    out = cdash.suggestions(builders.visit("Screening", builders.vitals()))
    assert isinstance(out, list)
