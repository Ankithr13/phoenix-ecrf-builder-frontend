"""Synthetic forms are valid and reproducible."""

import random

import pytest
from ecrf_testkit import builders as b
from ecrf_testkit import libs

from ecrf.schema import DraftECRF, FieldDef, make_field_id

pytestmark = pytest.mark.unit


def test_default_field_is_valid():
    f = b.field()
    assert isinstance(f, FieldDef) and f.type == "integer" and len(f.source.quote) >= 20


def test_typed_builders():
    assert b.number("Weight", 2, 300, "kg").max == 300
    assert b.choice().choices == ["Seated", "Supine"]
    assert b.date().type == "date" and b.text().type == "text" and b.boolean().type == "boolean"
    assert b.number(type="integer", lo=None, hi=None).min is None


def test_vitals_and_labs_carry_codes_and_ranges():
    for f in b.vitals() + b.labs():
        assert f.cdash and f.min is not None and f.max is not None and f.min < f.max
    assert len({f.name for f in b.vitals() + b.labs()}) == len(b.VITALS) + len(b.LABS)


def test_draft_assigns_field_ids():
    d = b.draft([b.visit("Screening"), b.visit("Week 4")])
    assert isinstance(d, DraftECRF)
    for form in d.forms:
        for f in form.fields:
            assert f.field_id == make_field_id(form.visit, f.name)


@pytest.mark.parametrize("seed", range(25))
def test_random_draft_is_reproducible_and_valid(seed):
    one, two = b.random_draft(seed), b.random_draft(seed)
    assert one.model_dump() == two.model_dump()
    assert DraftECRF.model_validate(one.model_dump()).model_dump() == one.model_dump()
    assert len(one.forms) == 4 and all(len(f.fields) == 8 for f in one.forms)
    ids = [f.field_id for form in one.forms for f in form.fields]
    assert len(ids) == len(set(ids))


def test_different_seeds_differ():
    assert b.random_draft(1).model_dump() != b.random_draft(2).model_dump()


@pytest.mark.parametrize("seed", range(10))
def test_protocol_text_is_reproducible_and_numbered(seed):
    t = b.protocol_text(seed)
    assert t == b.protocol_text(seed)
    assert f"SYN-{seed:04d}" in t
    for i in range(1, 7):
        assert f"\n{i}. Section {i} Heading" in t and f"\n{i}.2 Subsection {i}.2" in t


@pytest.mark.parametrize("edits", [1, 2, 5])
def test_typo_changes_exactly_that_many_letters(edits):
    s = b.SENTENCES[0]
    out = b.typo(s, random.Random(edits), edits)
    assert len(out) == len(s)
    assert sum(x.lower() != y.lower() for x, y in zip(s, out, strict=True)) == edits


def test_optional_library_table():
    have = libs.installed()
    assert set(have) == set(libs.PACKAGES.values())
    assert libs.have("pytest") is True and libs.have("no_such_library_xyz") is False
