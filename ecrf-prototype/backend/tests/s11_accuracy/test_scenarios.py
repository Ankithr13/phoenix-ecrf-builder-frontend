"""ecrf.evaluation on forms damaged in counted ways."""

import json

import pytest
from ecrf_testkit import cases

from ecrf import evaluation as ev
from ecrf.schema import DraftECRF

pytestmark = [pytest.mark.unit, pytest.mark.feature]

EXPECTED = cases.load(__file__, "expected.jsonl")
QUOTE = "This sentence stands in for a verbatim quote from the protocol."


def _drafts() -> dict[str, dict[str, DraftECRF]]:
    forms: dict[tuple[str, str], dict[str, list[dict]]] = {}
    for row in cases.load(__file__, "fields.jsonl"):
        row = dict(row)
        key = (row.pop("scenario"), row.pop("side"))
        visit = row.pop("visit")
        forms.setdefault(key, {}).setdefault(visit, []).append({**row, "source": {"section": "1", "quote": QUOTE}})
    out: dict[str, dict[str, DraftECRF]] = {}
    for (scenario, side), visits in forms.items():
        out.setdefault(scenario, {})[side] = DraftECRF(
            protocol_id=1, protocol_hash="0" * 64, backend="test", model="none",
            forms=[{"visit": v, "fields": fs} for v, fs in visits.items()])
    return out


DRAFTS = _drafts()


def report(case) -> ev.Report:
    return ev.compare(DRAFTS[case["scenario"]]["gold"], DRAFTS[case["scenario"]]["extracted"])


@pytest.mark.parametrize("case", EXPECTED, ids=cases.ids(EXPECTED, "scenario"))
def test_counts(case):
    r = report(case)
    o = case["overall"]
    assert (r.overall.gold, r.overall.extracted, r.overall.matched) == (o["gold"], o["extracted"], o["matched"])
    assert {v: (c.gold, c.extracted, c.matched) for v, c in r.by_visit.items()} == {
        v: (c["gold"], c["extracted"], c["matched"]) for v, c in case["by_visit"].items()}


@pytest.mark.parametrize("case", EXPECTED, ids=cases.ids(EXPECTED, "scenario"))
def test_missed_invented_and_wrong_are_named(case):
    r = report(case)

    def key(rows):
        return sorted((x["visit"], ev.name_key(x["name"])) for x in rows)
    assert key(r.missed) == key(case["missed"])
    assert key(r.invented) == key(case["invented"])
    got = sorted((w["visit"], ev.name_key(w["name"]), d["attribute"]) for w in r.wrong for d in w["differences"])
    assert got == sorted((w["visit"], ev.name_key(w["name"]), w["attribute"]) for w in case["wrong"])
    assert r.missing_visits == case["missing_visits"] and r.extra_visits == case["extra_visits"]


@pytest.mark.parametrize("case", EXPECTED, ids=cases.ids(EXPECTED, "scenario"))
def test_attribute_accuracy(case):
    r = report(case)
    for attr, want in case["attributes"].items():
        got = r.attributes[attr]
        assert (got["compared"], got["correct"]) == (want["compared"], want["correct"]), attr
        assert got["accuracy"] == (want["correct"] / want["compared"] if want["compared"] else None)


@pytest.mark.parametrize("case", EXPECTED, ids=cases.ids(EXPECTED, "scenario"))
def test_rates_follow_from_the_counts(case):
    o, c = case["overall"], report(case).overall
    assert c.precision == (o["matched"] / o["extracted"] if o["extracted"] else None)
    assert c.recall == (o["matched"] / o["gold"] if o["gold"] else None)
    if c.precision and c.recall:
        assert c.f1 == pytest.approx(2 * c.precision * c.recall / (c.precision + c.recall))
        assert min(c.precision, c.recall) - 1e-12 <= c.f1 <= max(c.precision, c.recall) + 1e-12


@pytest.mark.parametrize("case", EXPECTED, ids=cases.ids(EXPECTED, "scenario"))
def test_threshold_sweep(case):
    d = DRAFTS[case["scenario"]]
    rows = ev.sweep(d["gold"], d["extracted"], [s["threshold"] for s in case["sweep"]])
    assert [(r["threshold"], r["extracted"], r["matched"]) for r in rows] == [
        (s["threshold"], s["extracted"], s["matched"]) for s in case["sweep"]]
    kept = [r["extracted"] for r in rows]
    assert kept == sorted(kept, reverse=True), "a stricter threshold never keeps more"
    best = ev.best_threshold(rows)
    if best is not None:
        top = max(r["f1"] for r in rows if r["f1"] is not None)
        assert next(r for r in rows if r["threshold"] == best)["f1"] == top


@pytest.mark.parametrize("case", EXPECTED[::6], ids=cases.ids(EXPECTED[::6], "scenario"))
def test_a_form_scored_against_itself_is_perfect(case):
    gold = DRAFTS[case["scenario"]]["gold"]
    r = ev.compare(gold, gold)
    assert r.overall.precision == r.overall.recall == r.overall.f1 == 1.0
    assert r.missed == r.invented == r.wrong == [] and all(t["accuracy"] == 1.0 for t in r.attributes.values())


@pytest.mark.parametrize("case", EXPECTED[::6], ids=cases.ids(EXPECTED[::6], "scenario"))
def test_swapping_the_two_forms_swaps_precision_and_recall(case):
    d = DRAFTS[case["scenario"]]
    extracted = ev.at_threshold(d["extracted"], 0)      # the rejected placeholder counts on neither side
    live = DraftECRF.model_validate({**extracted.model_dump(), "forms": [
        {**f, "fields": [x for x in f["fields"] if x["status"] != "rejected"]} for f in extracted.model_dump()["forms"]]})
    a, b = ev.compare(d["gold"], live).overall, ev.compare(live, d["gold"]).overall
    assert (a.precision, a.recall, a.matched) == (b.recall, b.precision, b.matched)


@pytest.mark.parametrize("case", EXPECTED[::6], ids=cases.ids(EXPECTED[::6], "scenario"))
def test_comparing_changes_neither_form(case):
    d = DRAFTS[case["scenario"]]
    before = (d["gold"].model_dump_json(), d["extracted"].model_dump_json())
    ev.compare(d["gold"], d["extracted"])
    ev.sweep(d["gold"], d["extracted"], [80, 90])
    assert (d["gold"].model_dump_json(), d["extracted"].model_dump_json()) == before


@pytest.mark.parametrize("case", EXPECTED[::9], ids=cases.ids(EXPECTED[::9], "scenario"))
def test_report_is_json_and_text(case):
    r = report(case)
    data = json.loads(json.dumps(r.as_dict()))
    assert data["overall"]["gold"] == case["overall"]["gold"] and set(data["attributes"]) == set(ev.ATTRIBUTES)
    text = ev.render(r)
    assert f"Fields in the gold form   {case['overall']['gold']}" in text
    assert f"Missed ({len(case['missed'])})" in text and f"Invented ({len(case['invented'])})" in text
    for v in case["by_visit"]:
        assert f"  {v}" in text


def test_tables_are_current():
    gen = cases.generator(__file__)
    fields, expected = gen.build()
    assert gen.dumps(fields) == cases.read_text(__file__, "fields.jsonl")
    assert gen.dumps(expected) == cases.read_text(__file__, "expected.jsonl")


def test_the_scenarios_cover_every_kind_of_damage():
    assert any(not c["missed"] and not c["invented"] and not c["wrong"] for c in EXPECTED), "a perfect extraction"
    assert any(c["missing_visits"] for c in EXPECTED) and any(c["extra_visits"] for c in EXPECTED)
    assert {w["attribute"] for c in EXPECTED for w in c["wrong"]} == set(ev.ATTRIBUTES)
    assert sum(len(c["missed"]) for c in EXPECTED) > 50 and sum(len(c["invented"]) for c in EXPECTED) > 50
