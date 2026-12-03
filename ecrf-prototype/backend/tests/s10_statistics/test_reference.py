"""The plain-Python reference against scipy and numpy, where they are
installed, and against values from published tables."""

import math

import pytest

from . import reference as ref

pytestmark = [pytest.mark.unit, pytest.mark.numeric]

# Two-sided 95% critical values of Student's t, from any statistics table.
T_TABLE = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228,
           12: 2.179, 15: 2.131, 20: 2.086, 25: 2.060, 30: 2.042, 40: 2.021, 60: 2.000, 120: 1.980}


@pytest.mark.parametrize("df,value", sorted(T_TABLE.items()))
def test_t_critical_values_match_the_printed_table(df, value):
    assert ref.t_critical(df) == pytest.approx(value, abs=0.0006)


def test_t_approaches_the_normal():
    assert ref.t_critical(1_000_000) == pytest.approx(ref.Z_975, abs=1e-5)


@pytest.mark.parametrize("df", [1, 2, 3, 5, 9, 15, 29, 59, 200])
@pytest.mark.parametrize("t", [0.0, 0.1, 0.5, 1.0, 2.0, 2.5, 5.0, 12.0, 60.0])
def test_p_values_match_scipy(df, t):
    stats = pytest.importorskip("scipy.stats")
    assert ref.t_two_sided_p(t, df) == pytest.approx(2 * stats.t.sf(t, df), rel=1e-9, abs=1e-14)


@pytest.mark.parametrize("df", [1, 2, 4, 11, 30, 100])
def test_p_at_the_critical_value_is_five_percent(df):
    assert ref.t_two_sided_p(ref.t_critical(df), df) == pytest.approx(0.05, abs=1e-10)


def test_p_is_symmetric_and_falls_as_t_grows():
    assert ref.t_two_sided_p(-2.0, 7) == ref.t_two_sided_p(2.0, 7)
    ps = [ref.t_two_sided_p(t, 7) for t in (0, 0.5, 1, 2, 4, 8)]
    assert ps == sorted(ps, reverse=True) and ps[0] == 1.0


@pytest.mark.parametrize("a,b,x", [(0.5, 0.5, 0.3), (2, 3, 0.4), (5, 1, 0.9), (1, 1, 0.25), (10, 10, 0.5), (0.5, 4.5, 0.01)])
def test_incomplete_beta_matches_scipy(a, b, x):
    special = pytest.importorskip("scipy.special")
    assert ref.incomplete_beta(a, b, x) == pytest.approx(special.betainc(a, b, x), rel=1e-10)


def test_incomplete_beta_edges():
    assert ref.incomplete_beta(2, 3, 0) == 0.0 and ref.incomplete_beta(2, 3, 1) == 1.0
    assert ref.incomplete_beta(1, 1, 0.37) == pytest.approx(0.37)


SAMPLES = [[1.0, 2.0], [5.0], [3.0, 3.0, 3.0], [120.5, 131.0, 118.25, 140.0, 126.5], [-2.0, 0.0, 2.0, 100.0],
           [float(x) for x in range(1, 51)]]


@pytest.mark.parametrize("xs", SAMPLES, ids=[f"n{len(s)}" for s in SAMPLES])
def test_summary_matches_numpy(xs):
    np = pytest.importorskip("numpy")
    s = ref.summary(xs)
    assert s["mean"] == pytest.approx(np.mean(xs)) and s["median"] == pytest.approx(np.median(xs))
    assert (s["min"], s["max"], s["n"]) == (min(xs), max(xs), len(xs))
    if len(xs) > 1:
        assert s["sd"] == pytest.approx(np.std(xs, ddof=1))
    else:
        assert s["sd"] is None


def test_empty_summary_is_nothing():
    assert ref.summary([]) is None


def row(subject, visit, value=None, text=None, repeat=1, field="SBP"):
    return {"subject_id": subject, "visit": visit, "field_name": field, "repeat_num": repeat, "value_num": value,
            "value_text": text}


def test_the_dropout_example_from_the_code_comment():
    """Four completers at -18, -12, -20 and -4, and one dropout: the mean
    change is -13.5, not -10.8."""
    rows = []
    for i, change in enumerate([-18, -12, -20, -4], 1):
        rows += [row(f"S{i}", "B", 150.0), row(f"S{i}", "E", 150.0 + change)]
    rows.append(row("S5", "B", 150.0))
    r = ref.change_from_baseline(rows, "SBP", "B", "E")
    assert r["n"] == 4 and r["mean"] == -13.5
    assert r["sd"] == pytest.approx(math.sqrt(((-4.5) ** 2 + 1.5 ** 2 + (-6.5) ** 2 + 9.5 ** 2) / 3))


def test_change_matches_scipy_on_a_small_example():
    stats = pytest.importorskip("scipy.stats")
    base, end = [150.0, 142.0, 160.0, 155.0, 149.0, 171.0], [141.0, 140.0, 148.0, 151.0, 150.0, 158.0]
    rows = [row(f"S{i}", "B", b) for i, b in enumerate(base)] + [row(f"S{i}", "E", e) for i, e in enumerate(end)]
    r = ref.change_from_baseline(rows, "SBP", "B", "E")
    t = stats.ttest_rel(end, base)
    ci = t.confidence_interval(0.95)
    assert r["t"] == pytest.approx(t.statistic) and r["p"] == pytest.approx(t.pvalue)
    assert (r["ci_low"], r["ci_high"]) == (pytest.approx(ci.low), pytest.approx(ci.high))


def test_repeats_are_averaged_before_anything_else():
    rows = [row("S1", "B", 150.0, repeat=1), row("S1", "B", 156.0, repeat=2), row("S1", "B", None, repeat=3),
            row("S2", "B", 140.0)]
    assert ref.subject_visit_means(rows, "SBP") == {("S1", "B"): 153.0, ("S2", "B"): 140.0}
    assert ref.descriptive(rows, "SBP", "B", None)["baseline"]["mean"] == 146.5


@pytest.mark.parametrize("k,n,low,high", [(0, 10, 0.0, 0.2775), (10, 10, 0.7225, 1.0), (5, 10, 0.2366, 0.7634),
                                          (1, 20, 0.0089, 0.2361), (45, 100, 0.3561, 0.5476)])
def test_wilson_interval_against_published_values(k, n, low, high):
    rows = []
    for i in range(n):
        rows += [row(f"S{i}", "B", 100.0), row(f"S{i}", "E", 90.0 if i < k else 100.0)]
    r = ref.responder_rate(rows, "SBP", "B", "E", {"on": "change", "op": "<", "value": 0})
    assert (r["responders"], r["n"]) == (k, n)
    assert r["ci_low"] == pytest.approx(low, abs=0.0006) and r["ci_high"] == pytest.approx(high, abs=0.0006)


def test_frequency_takes_each_subjects_first_answer():
    rows = [row("S1", "V", text="Supine", repeat=2, field="Pos"), row("S1", "V", text="Seated", repeat=1, field="Pos"),
            row("S2", "V", text="Seated", field="Pos"), row("S3", "W", text="Standing", field="Pos")]
    r = ref.frequency(rows, "Pos", "V", subjects=5)
    assert r == {"n": 2, "missing": 3, "categories": {"Seated": {"count": 2, "percent": 100.0}}}


def test_percent_missing_ignores_repeats_beyond_the_form():
    rows = [row("S1", "V", 1.0, repeat=1), row("S1", "V", 1.0, repeat=2), row("S1", "V", 1.0, repeat=9)]
    assert ref.percent_missing(rows, "SBP", {"V": 3}, subjects=2) == {"percent": 100.0 * 4 / 6, "expected": 6, "present": 2}
    assert ref.percent_missing(rows, "SBP", {}, subjects=2) is None


def test_treatment_emergent_counts_events_on_or_after_the_start():
    rows = [row("S1", "V1", text="2026-01-10", field="Visit date"), row("S1", "V1", text="2026-01-10", field="AE"),
            row("S2", "V1", text="2026-01-10", field="Visit date"), row("S2", "V1", text="2026-01-09", field="AE"),
            row("S3", "V1", text="2026-01-10", field="Visit date"),
            row("S4", "V1", text="2026-01-12", field="AE")]
    assert ref.teae_count(rows, "AE", "Visit date", None) == {"subjects": 1, "denominator": 3, "percent": 100.0 / 3}
    assert ref.teae_count([], "AE", "Visit date", None) is None
