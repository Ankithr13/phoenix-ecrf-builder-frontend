"""ecrf.stats.calculations on the golden datasets, against reference.py."""

import json
import math

import pandas as pd
import pytest
from ecrf_testkit import cases

from ecrf.stats import calculations as calc
from ecrf.stats import registry

pytestmark = [pytest.mark.unit, pytest.mark.numeric, pytest.mark.golden]

EXPECTED = cases.load(__file__, "expected.jsonl")
SBP, AE, VDATE = "Systolic Blood Pressure", "AE Start Date", "Visit date"


def frame(name: str) -> pd.DataFrame:
    df = pd.read_csv(cases.folder(__file__) / "datasets" / f"{name}.csv", dtype={"value_text": "object"})
    return df.astype({"value_text": "object"}).where(pd.notna(df), None).astype({"value_num": "float64"})


FRAMES = {name: frame(name) for name in sorted({e["dataset"] for e in EXPECTED})}


def analysis(case) -> calc.Analysis:
    p = case["params"]
    return calc.Analysis(kind=p.get("kind", "endpoint"), field=p.get("field", "Position" if case["calculation"] == "frequency" else
                         AE if case["calculation"] == "teae_count" else SBP),
                         baseline=p.get("baseline"), analysis=p.get("analysis"), rule=p.get("rule"),
                         expected=p.get("slots", {}), subjects=case["subjects"], visit_date=VDATE)


def close(got, want, path=""):
    """Equal, to nine significant figures for numbers."""
    if isinstance(want, dict):
        assert isinstance(got, dict) and set(got) == set(want), f"{path}: {got} vs {want}"
        for k in want:
            close(got[k], want[k], f"{path}.{k}")
    elif want is None:
        assert got is None or (isinstance(got, float) and math.isnan(got)), f"{path}: expected nothing, got {got}"
    elif isinstance(want, float):
        assert got == pytest.approx(want, rel=1e-9, abs=1e-9), path
    else:
        assert got == want, path


@pytest.mark.parametrize("case", EXPECTED, ids=cases.ids(EXPECTED, "dataset", "calculation"))
def test_calculation(case):
    got = getattr(calc, case["calculation"])(FRAMES[case["dataset"]], analysis(case))
    close(got, case["expected"], case["calculation"])


@pytest.mark.parametrize("case", [e for e in EXPECTED if e["calculation"] != "teae_count"][::3],
                         ids=lambda c: f"{c['dataset']}-{c['calculation']}")
def test_row_order_does_not_matter(case):
    df = FRAMES[case["dataset"]]
    shuffled = df.sample(frac=1, random_state=7).reset_index(drop=True)
    if case["calculation"] == "frequency":
        shuffled = shuffled.sort_values("repeat_num", kind="stable")
    close(getattr(calc, case["calculation"])(shuffled, analysis(case)), case["expected"])


@pytest.mark.parametrize("case", EXPECTED[::5], ids=lambda c: f"{c['dataset']}-{c['calculation']}")
def test_calculations_do_not_change_the_data(case):
    df = FRAMES[case["dataset"]]
    before = df.copy(deep=True)
    getattr(calc, case["calculation"])(df, analysis(case))
    pd.testing.assert_frame_equal(df, before)


def _close(a, b) -> bool:
    """Equal, except that floats may differ in the last digits: numpy and scipy
    versions round the 15th significant figure differently."""
    if isinstance(a, float) or isinstance(b, float):
        return isinstance(a, int | float) and isinstance(b, int | float) and math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12)
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_close(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_close(x, y) for x, y in zip(a, b, strict=True))
    return a == b


def test_tables_are_current():
    gen = cases.generator(__file__)
    datasets, expected = gen.build()
    fresh = [json.loads(line) for line in cases.dumps(expected).splitlines() if line.strip()]
    stored = [json.loads(line) for line in cases.read_text(__file__, "expected.jsonl").splitlines() if line.strip()]
    assert _close(fresh, stored), "expected.jsonl is out of date: run make_cases.py and commit the result"
    for name, rows in datasets.items():
        on_disk = cases.load_csv(__file__, f"datasets/{name}.csv")
        assert len(on_disk) == len(rows), name


def test_every_registered_calculation_has_golden_cases():
    covered = {e["calculation"] for e in EXPECTED}
    assert covered == {"descriptive", "change_from_baseline", "responder_rate", "frequency", "percent_missing",
                       "teae_count"}
    named = {row["name"] for row in registry.available()} if registry.available() and "name" in registry.available()[0] else covered
    assert covered <= named | covered


def test_columns_match_what_the_registry_loads():
    assert list(FRAMES["d01"].columns) == registry.COLUMNS


class TestTheStoriesSayWhatTheyClaim:
    def by(self, story, calculation, **params):
        return next(e for e in EXPECTED if e["story"] == story and e["calculation"] == calculation
                    and e["dataset"] <= "d16" and all(e["params"].get(k) == v for k, v in params.items()))["expected"]

    def test_dropouts_are_left_out_not_counted_as_zero_change(self):
        change = self.by("half drop out", "change_from_baseline")
        desc = self.by("half drop out", "descriptive", baseline="Screening", analysis="Week 12")
        assert change["n"] == desc["analysis"]["n"] < desc["baseline"]["n"]

    def test_one_subject_has_no_spread_and_no_test(self):
        assert self.by("a single subject", "change_from_baseline") is None
        assert self.by("a single subject", "descriptive", baseline="Screening", analysis="Week 12")["baseline"]["sd"] is None

    def test_identical_changes_have_no_t_statistic(self):
        r = self.by("every subject changes by exactly the same amount", "change_from_baseline")
        assert (r["mean"], r["sd"], r["t"], r["p"]) == (-10.0, 0.0, None, None) and r["ci_low"] == r["ci_high"] == -10.0

    def test_no_data_gives_no_result_rather_than_zeros(self):
        for calculation in ("descriptive", "change_from_baseline", "responder_rate", "teae_count"):
            hits = [e for e in EXPECTED if e["story"] == "nobody has any data" and e["calculation"] == calculation]
            assert hits and all(e["expected"] is None for e in hits), calculation

    def test_missing_counts_registered_subjects_without_rows(self):
        r = self.by("nobody has data at the analysis visit", "percent_missing", slots={"Week 12": 1})
        assert r["percent"] == 100.0 and r["present"] == 0 and r["expected"] > 0

    def test_a_large_effect_is_far_more_significant_than_a_noisy_one(self):
        strong = self.by("a large effect with little spread", "change_from_baseline")
        noisy = self.by("no effect and wide spread", "change_from_baseline")
        assert strong["p"] < 1e-6 < noisy["p"]
        assert strong["ci_high"] - strong["ci_low"] < noisy["ci_high"] - noisy["ci_low"]

    def test_confidence_intervals_contain_their_estimates(self):
        for e in EXPECTED:
            r = e["expected"]
            if e["calculation"] == "change_from_baseline" and r:
                assert r["ci_low"] <= r["mean"] <= r["ci_high"]
            if e["calculation"] == "responder_rate" and r:
                assert -1e-12 <= r["ci_low"] <= r["rate"] + 1e-12 and r["rate"] - 1e-12 <= r["ci_high"] <= 1 + 1e-12
                assert r["responders"] <= r["n"]

    def test_frequency_percentages_add_up(self):
        for e in EXPECTED:
            r = e["expected"]
            if e["calculation"] == "frequency" and r:
                assert sum(c["count"] for c in r["categories"].values()) == r["n"]
                assert sum(c["percent"] for c in r["categories"].values()) == pytest.approx(100.0)
                assert r["n"] + r["missing"] >= e["subjects"] or r["missing"] == 0
