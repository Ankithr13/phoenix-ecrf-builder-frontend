"""Request builders and form readers."""

import pytest
from ecrf_testkit import entry, forms

pytestmark = pytest.mark.api


def test_reading_shapes():
    assert entry.reading("Weight", 70.5) == {"field_name": "Weight", "repeat_num": 1, "value": 70.5}
    nd = entry.not_done("ECG Result", "Machine unavailable")
    assert nd["completion_status"] == "not_done" and nd["completion_reason"] == "Machine unavailable"
    assert nd["value"] is None


def test_payload_and_one():
    p = entry.one(7, "BGH-001", "Screening", "Weight", 70.5, repeat=2, reason="typo")
    assert p == {"protocol_id": 7, "subject_id": "BGH-001", "visit": "Screening", "reason": "typo",
                 "readings": [{"field_name": "Weight", "repeat_num": 2, "value": 70.5}]}
    assert entry.submit_body(7, "BGH-001", "Day 1") == {"protocol_id": 7, "subject_id": "BGH-001", "visit": "Day 1"}


def test_visit_dates_are_in_order():
    dates = [entry.CONSENT_DATE] + [entry.VISIT_DATES[v] for v in forms.SAMPLE_MODEL_VISITS]
    assert dates == sorted(dates)


@pytest.mark.parametrize("visit", forms.SAMPLE_VISITS)
def test_plausible_values_are_inside_every_range(locked_world, visit):
    d = locked_world.draft()
    for f in forms.fields(d, visit):
        for n in range(1, f["repeats"] + 1):
            v = entry.plausible(f, visit, n)
            if f["type"] in forms.NUMERIC:
                if f.get("min") is not None:
                    assert v >= f["min"], f["name"]
                if f.get("max") is not None:
                    assert v <= f["max"], f["name"]
                assert isinstance(v, int) == (f["type"] == "integer"), f["name"]
            elif f["type"] == "choice":
                assert v in f["choices"]


@pytest.mark.parametrize("visit", forms.SAMPLE_VISITS)
def test_clean_visit_covers_every_slot_once(locked_world, visit):
    d = locked_world.draft()
    readings = entry.clean_visit(d, visit)
    keys = [(r["field_name"], r["repeat_num"]) for r in readings]
    assert len(keys) == len(set(keys))
    derived = entry.computed_by_server(forms.fields(d, visit))
    expected = {(f["name"], n) for f in forms.fields(d, visit) if f["name"] not in derived
                and f.get("collected", True) for n in range(1, f["repeats"] + 1)}
    assert set(keys) == expected


def test_overrides_skip_and_ellipsis(locked_world):
    d = locked_world.draft()
    rs = entry.clean_visit(d, "Screening", overrides={forms.WEIGHT: 99.9, (forms.SBP, 2): 111, forms.HEIGHT: ...},
                           skip=(forms.DBP,))
    by = {(r["field_name"], r["repeat_num"]): r["value"] for r in rs}
    assert by[(forms.WEIGHT, 1)] == 99.9
    assert by[(forms.SBP, 2)] == 111 and by[(forms.SBP, 1)] != 111
    assert not any(name == forms.HEIGHT for name, _ in by)
    assert not any(name == forms.DBP for name, _ in by)


def test_required_only_is_a_subset(locked_world):
    d = locked_world.draft()
    full = {(r["field_name"], r["repeat_num"]) for r in entry.clean_visit(d, "Week 12")}
    req = {(r["field_name"], r["repeat_num"]) for r in entry.clean_visit(d, "Week 12", required_only=True)}
    assert req <= full


@pytest.mark.parametrize("side", ["above", "below"])
def test_out_of_range_is_outside(locked_world, side):
    f = locked_world.field("Screening", forms.SBP)
    v = entry.out_of_range(f, side)
    assert v > f["max"] if side == "above" else v < f["min"]
    assert isinstance(v, int)


def test_out_of_range_needs_a_bound():
    with pytest.raises(AssertionError, match="no maximum"):
        entry.out_of_range({"name": "X", "type": "integer", "max": None})


class TestForms:
    def test_counts_match_the_sample(self, locked_world):
        d = locked_world.draft()
        assert forms.count(d) == sum(len(forms.fields(d, v)) for v in forms.visits(d))
        placed_by_code = 12 + len(forms.SAMPLE_MODEL_VISITS)   # the Foundation form, and a visit date per visit
        assert len(forms.foundation_fields(d)) == placed_by_code
        assert len(forms.model_fields(d)) == forms.count(d) - placed_by_code

    def test_walk_names_of_type(self, locked_world):
        d = locked_world.draft()
        assert len(list(forms.walk(d))) == forms.count(d)
        assert forms.SBP in forms.names(d, "Screening")
        assert all(f["type"] == "date" for _, f in forms.of_type(d, "date"))
        assert all(f.get("min") is not None or f.get("max") is not None for _, f in forms.with_range(d))

    def test_slots_count_repeats(self, locked_world):
        d = locked_world.draft()
        slots = forms.slots(d, "Screening")
        assert len(slots) == sum(f["repeats"] for f in forms.fields(d, "Screening"))
        assert len(slots) > len(forms.fields(d, "Screening"))
        assert (forms.SBP, 3) in slots

    def test_every_model_visit_has_a_visit_date(self, locked_world):
        d = locked_world.draft()
        for v in forms.SAMPLE_MODEL_VISITS:
            assert forms.field(d, v, forms.VISIT_DATE)["allow_not_done"] is True

    def test_expected_pages(self, locked_world):
        d = locked_world.draft()
        assert forms.expected_pages(d) == len(forms.visits(d))
