"""The pieces of ecrf.evaluation, and its command line."""

import json

import pytest
from ecrf_testkit import builders as b

from ecrf import evaluation as ev
from ecrf import foundation

pytestmark = [pytest.mark.unit, pytest.mark.feature]


@pytest.mark.parametrize("a,same", [
    ("Systolic Blood Pressure", "systolic blood pressure"), ("Weight", "  WEIGHT "), ("ECG Result", "ecg"),
    ("Haemoglobin Level", "haemoglobin"), ("Six-Minute Walk Distance", "six minute walk distance"),
    ("The Value of HbA1c", "hba1c"), ("Heart-Rate", "heart rate"), ("Temperature (C)", "temperature c"),
])
def test_names_that_mean_the_same_field(a, same):
    assert ev.name_key(a) == ev.name_key(same)


@pytest.mark.parametrize("a,other", [("Systolic Blood Pressure", "Diastolic Blood Pressure"), ("Weight", "Height"),
                                     ("AE Start Date", "AE End Date"), ("QTcF Interval", "QT Interval")])
def test_names_that_are_different_fields(a, other):
    assert ev.name_key(a) != ev.name_key(other)


def test_a_name_made_only_of_filler_words_keeps_them():
    assert ev.name_key("Result") == "result" and ev.name_key("The Value") == "the value"


@pytest.mark.parametrize("a,same", [("bpm", "beats/min"), ("BPM", "Beats per minute"), ("mmHg", "mm Hg"), ("C", "°C"),
                                    ("kg/m2", "kg/m^2"), ("ms", "msec"), ("%", "percent"), ("mg/dL", "MG/DL"),
                                    ("mg / dL", "mg/dL")])
def test_units_that_mean_the_same(a, same):
    assert ev.unit_key(a) == ev.unit_key(same)


@pytest.mark.parametrize("a,other", [("kg", "lb"), ("mmHg", "kPa"), ("mg/dL", "mmol/L"), ("ms", "s"), ("C", "F")])
def test_units_that_differ(a, other):
    assert ev.unit_key(a) != ev.unit_key(other)


def test_no_unit_is_only_equal_to_no_unit():
    assert ev.unit_key(None) is None and ev.unit_key("kg") is not None


def test_pairing_prefers_the_code_to_the_name():
    gold = [b.field("Pulse", "integer", cdash="PULSE"), b.field("Heart Rate", "integer")]
    extracted = [b.field("Heart Rate", "integer", cdash="PULSE")]
    pairs, left_g, left_e = ev.pair(gold, extracted)
    assert [(g.name, e.name) for g, e in pairs] == [("Pulse", "Heart Rate")]
    assert [f.name for f in left_g] == ["Heart Rate"] and left_e == []


def test_each_field_is_paired_once():
    gold = [b.field("Weight", "decimal")]
    extracted = [b.field("Weight", "decimal"), b.field("WEIGHT", "decimal")]
    pairs, left_g, left_e = ev.pair(gold, extracted)
    assert len(pairs) == 1 and left_g == [] and len(left_e) == 1


def test_fields_are_only_paired_within_a_visit():
    gold = b.draft([b.visit("Screening", [b.field("Weight", "decimal")])])
    extracted = b.draft([b.visit("Week 4", [b.field("Weight", "decimal")])])
    r = ev.compare(gold, extracted)
    assert r.overall.matched == 0 and r.missing_visits == ["Screening"] and r.extra_visits == ["Week 4"]
    assert r.overall.precision == 0.0 and r.overall.recall == 0.0 and r.overall.f1 == 0.0


def test_foundation_fields_are_not_scored():
    gold = b.draft([foundation.form(), b.visit("Screening", [foundation.visit_date(), b.field("Weight", "decimal")])])
    extracted = b.draft([b.visit("Screening", [b.field("Weight", "decimal")])])
    r = ev.compare(gold, extracted)
    assert (r.overall.gold, r.overall.extracted, r.overall.matched) == (1, 1, 1)
    assert list(r.by_visit) == ["Screening"] and r.missing_visits == []


def test_rejected_fields_do_not_count_as_extracted():
    gold = b.draft([b.visit("V", [b.field("Weight", "decimal")])])
    extracted = b.draft([b.visit("V", [b.field("Weight", "decimal", status="rejected")])])
    r = ev.compare(gold, extracted)
    assert (r.overall.extracted, r.overall.matched, r.overall.recall, r.overall.precision) == (0, 0, 0.0, None)
    assert [m["name"] for m in r.missed] == ["Weight"]


def test_two_empty_forms_have_no_rates():
    empty = b.draft([])
    c = ev.compare(empty, empty).overall
    assert (c.precision, c.recall, c.f1) == (None, None, None)


@pytest.mark.parametrize("attr,gold_kw,extracted_kw,same", [
    ("unit", {"unit": "bpm"}, {"unit": "beats/min"}, True), ("unit", {"unit": "kg"}, {"unit": None}, False),
    ("min", {"min": 60}, {"min": 60.0}, True), ("min", {"min": 60}, {"min": None}, False),
    ("max", {"max": 250}, {"max": 251}, False), ("required", {"required": True}, {"required": False}, False),
    ("repeats", {"repeats": 3}, {"repeats": 3}, True), ("repeats", {"repeats": 3}, {"repeats": 1}, False),
])
def test_attribute_comparison(attr, gold_kw, extracted_kw, same):
    gold = b.draft([b.visit("V", [b.field("Heart Rate", "integer", **gold_kw)])])
    extracted = b.draft([b.visit("V", [b.field("Heart Rate", "integer", **extracted_kw)])])
    r = ev.compare(gold, extracted)
    assert r.attributes[attr]["correct"] == (1 if same else 0)
    assert bool(r.wrong) is not same


def test_choices_compare_without_order_or_case():
    gold = b.draft([b.visit("V", [b.choice("Position", ("Seated", "Supine"))])])
    same = b.draft([b.visit("V", [b.choice("Position", ("SUPINE", "seated"))])])
    other = b.draft([b.visit("V", [b.choice("Position", ("Seated", "Standing"))])])
    assert ev.compare(gold, same).wrong == []
    assert ev.compare(gold, other).wrong[0]["differences"][0]["attribute"] == "choices"


class TestThreshold:
    def draft(self):
        return b.draft([b.visit("V", [b.field("Real A", "integer", match_score=99.0), b.field("Real B", "integer", match_score=91.0),
                                      b.field("Invented", "integer", match_score=84.0),
                                      b.field("Was Rejected", "integer", match_score=70.0, status="rejected")])])

    def kept(self, t):
        return [f.name for f in ev.at_threshold(self.draft(), t).forms[0].fields if f.status != "rejected"]

    @pytest.mark.parametrize("t,names", [(0, ["Real A", "Real B", "Invented", "Was Rejected"]),
                                         (70, ["Real A", "Real B", "Invented", "Was Rejected"]),
                                         (70.1, ["Real A", "Real B", "Invented"]), (84, ["Real A", "Real B", "Invented"]),
                                         (85, ["Real A", "Real B"]), (91, ["Real A", "Real B"]), (95, ["Real A"]),
                                         (99, ["Real A"]), (100, [])])
    def test_a_field_is_kept_when_its_score_reaches_the_threshold(self, t, names):
        assert self.kept(t) == names

    def test_fields_without_a_score_and_foundation_fields_are_left_alone(self):
        d = b.draft([foundation.form(), b.visit("V", [b.field("Unscored", "integer")])])
        out = ev.at_threshold(d, 100)
        assert out.model_dump() == d.model_dump()

    def test_logged_rejections_come_back_when_the_threshold_drops(self):
        d = self.draft()
        d.rejections.append(ev.DraftECRF.model_fields["rejections"].annotation.__args__[0](
            visit="V", name="Logged Only", quote="a quote that was not found in the protocol", section="7.1",
            score=62.0, reason="quote not found in protocol text"))
        assert "Logged Only" not in [f.name for f in ev.at_threshold(d, 90).forms[0].fields if f.status != "rejected"]
        assert "Logged Only" in [f.name for f in ev.at_threshold(d, 60).forms[0].fields if f.status != "rejected"]

    def test_the_original_is_not_changed(self):
        d = self.draft()
        before = d.model_dump_json()
        ev.at_threshold(d, 95)
        assert d.model_dump_json() == before

    def test_best_threshold_prefers_the_stricter_on_a_tie(self):
        rows = [{"threshold": 80, "f1": 0.9}, {"threshold": 90, "f1": 0.9}, {"threshold": 95, "f1": 0.7}]
        assert ev.best_threshold(rows) == 90
        assert ev.best_threshold([{"threshold": 80, "f1": None}]) is None and ev.best_threshold([]) is None

    def test_sweep_finds_the_threshold_that_drops_the_invention(self):
        gold = b.draft([b.visit("V", [b.field("Real A", "integer"), b.field("Real B", "integer")])])
        rows = ev.sweep(gold, self.draft(), [60, 80, 85, 90, 95])
        assert ev.best_threshold(rows) == 90
        assert next(r for r in rows if r["threshold"] == 90)["f1"] == 1.0


class TestCommandLine:
    @pytest.fixture
    def files(self, tmp_path):
        gold = b.draft([b.visit("Screening", [b.field("Weight", "decimal", unit="kg"), b.field("Height", "decimal", unit="cm")])])
        extracted = b.draft([b.visit("Screening", [b.field("Weight", "decimal", unit="lb", match_score=97.0),
                                                   b.field("Grip Strength", "decimal", match_score=71.0)])])
        g, e = tmp_path / "gold.json", tmp_path / "extracted.json"
        g.write_text(gold.model_dump_json(), encoding="utf-8")
        e.write_text(json.dumps({"draft": extracted.model_dump()}), encoding="utf-8")   # the API's envelope works too
        return str(g), str(e)

    def test_text_report(self, files, capsys):
        assert ev.main(list(files)) == 0
        out = capsys.readouterr().out
        assert "Precision                  50.0%" in out and "Recall                     50.0%" in out
        assert "Screening: Height" in out and "Screening: Grip Strength" in out
        assert "unit 'lb' should be 'kg'" in out

    def test_json_report_with_sweep(self, files, capsys):
        assert ev.main([*files, "--json", "--sweep", "70", "100", "10"]) == 0
        data = json.loads(capsys.readouterr().out)
        assert data["overall"] == {"gold": 2, "extracted": 2, "matched": 1, "precision": 0.5, "recall": 0.5, "f1": 0.5}
        assert [r["threshold"] for r in data["sweep"]] == [70.0, 80.0, 90.0, 100.0]
        assert data["best_threshold"] == 90.0

    def test_text_sweep(self, files, capsys):
        assert ev.main([*files, "--sweep", "80", "90", "10"]) == 0
        assert "Best F1 at threshold 90" in capsys.readouterr().out

    @pytest.mark.parametrize("sweep", [["90", "80", "5"], ["80", "90", "0"], ["80", "90", "-1"]])
    def test_a_backwards_sweep_is_refused(self, files, capsys, sweep):
        assert ev.main([*files, "--sweep", *sweep]) == 2
        assert "error" in capsys.readouterr().err

    def test_a_missing_file_exits_one(self, files, capsys):
        assert ev.main([files[0], "/no/such/file.json"]) == 1
        assert "error" in capsys.readouterr().err

    def test_a_file_that_is_not_a_form_exits_one(self, files, tmp_path, capsys):
        bad = tmp_path / "bad.json"
        bad.write_text('{"forms": "none"}', encoding="utf-8")
        assert ev.main([files[0], str(bad)]) == 1


def test_scoring_the_sample_extraction_against_itself(draft_world):
    """The real pipeline output is a form this module can read."""
    draft = ev.DraftECRF.model_validate(draft_world.draft())
    r = ev.compare(draft, draft)
    assert r.overall.f1 == 1.0 and r.overall.gold == draft.summary["fields_kept"]
    rows = ev.sweep(draft, draft, [50, 90, 100])
    assert rows[0]["extracted"] == draft.summary["fields_generated"], "at 50 the rejected field comes back"
    assert rows[1]["extracted"] == draft.summary["fields_kept"]
