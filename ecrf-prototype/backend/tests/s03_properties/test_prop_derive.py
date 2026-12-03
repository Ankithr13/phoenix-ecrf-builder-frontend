"""Derived values against the independent oracle, for any plausible input."""

import math

import pytest
from ecrf_testkit import branch, builders, oracles
from hypothesis import assume, given
from hypothesis import strategies as st

from ecrf import derive

from . import strategies as gen

pytestmark = [pytest.mark.unit, pytest.mark.property, pytest.mark.numeric]


def by_key(result):
    return {d.key: d.value for d in result}


@branch.skip_unless(branch.has(derive, "half_up"), "derive.half_up")
@given(st.decimals(min_value=-1000, max_value=1000, places=3), st.integers(0, 2))
def test_half_up_matches_decimal_rounding(x, places):
    # Skip the knife edge: within a thousandth of a half, the float may sit on either side.
    scaled = x.scaleb(places)
    assume(abs((scaled % 1) - oracles.D("0.5")) > oracles.D("0.001"))
    assert derive.half_up(float(x), places) == float(oracles.round_half_up(x, places))


@branch.skip_unless(branch.has(derive, "half_up"), "derive.half_up")
@given(st.integers(-10_000, 10_000))
def test_half_up_leaves_whole_numbers_alone(n):
    assert derive.half_up(float(n)) == n


@branch.skip_unless(branch.has(derive, "half_up"), "derive.half_up")
@given(st.integers(-1000, 1000))
def test_exact_halves_go_up(n):
    assert derive.half_up(n + 0.5) == n + 1


@branch.skip_unless(branch.has(derive, "half_up"), "derive.half_up")
@given(gen.finite, st.integers(0, 3))
def test_half_up_is_within_half_a_unit(x, places):
    step = 10 ** -places
    assert abs(derive.half_up(x, places) - x) <= step / 2 + 1e-9 * max(1, abs(x))


@given(gen.weights_kg, gen.heights_cm)
def test_bmi_and_bsa(weight, height):
    got = by_key(derive.compute({"weight": (weight, "kg"), "height": (height, "cm")}))
    assert got["bmi"] == pytest.approx(float(oracles.bmi(weight, height)), abs=0.1001)
    assert got["bsa"] == pytest.approx(float(oracles.bsa(weight, height)), abs=0.0101)


@given(gen.weights_kg, gen.heights_cm)
def test_bmi_is_the_same_in_any_unit(weight, height):
    metric = by_key(derive.compute({"weight": (weight, "kg"), "height": (height, "cm")}))["bmi"]
    imperial = by_key(derive.compute({"weight": (weight / 0.45359237, "lb"), "height": (height / 2.54, "in")}))["bmi"]
    metres = by_key(derive.compute({"weight": (weight, None), "height": (height / 100, "m")}))["bmi"]
    assert imperial == pytest.approx(metric, abs=0.1001) and metres == pytest.approx(metric, abs=0.1001)


@given(gen.weights_kg, gen.heights_cm, st.floats(1.01, 1.5))
def test_bmi_rises_with_weight_and_falls_with_height(weight, height, factor):
    base = by_key(derive.compute({"weight": (weight, "kg"), "height": (height, "cm")}))["bmi"]
    heavier = by_key(derive.compute({"weight": (weight * factor, "kg"), "height": (height, "cm")}))["bmi"]
    taller = by_key(derive.compute({"weight": (weight, "kg"), "height": (height * factor, "cm")}))["bmi"]
    assert heavier >= base >= taller


@given(gen.pressures, gen.pressures)
def test_pressures(sbp, dbp):
    got = by_key(derive.compute({"sbp": (sbp, "mmHg"), "dbp": (dbp, "mmHg")}))
    assert got["map"] == pytest.approx(float(oracles.mean_arterial_pressure(sbp, dbp)), abs=0.1001)
    assert got["pulse_pressure"] == float(oracles.pulse_pressure(sbp, dbp))
    if sbp >= dbp:
        assert dbp - 0.05 <= got["map"] <= sbp + 0.05


@branch.gap("blood pressure entered in kPa is converted before the derived values are computed")
@given(gen.pressures, gen.pressures)
def test_kpa_inputs_give_the_mmhg_answer(sbp, dbp):
    mmhg = by_key(derive.compute({"sbp": (sbp, "mmHg"), "dbp": (dbp, "mmHg")}))
    kpa = by_key(derive.compute({"sbp": (sbp * 0.133322, "kPa"), "dbp": (dbp * 0.133322, "kPa")}))
    assert kpa["map"] == pytest.approx(mmhg["map"], abs=0.1001)
    assert kpa["pulse_pressure"] == pytest.approx(mmhg["pulse_pressure"], abs=0.1001)


@given(gen.qt_ms, gen.heart_rates)
def test_qtcf_from_heart_rate(qt, hr):
    got = by_key(derive.compute({"qt": (qt, "ms"), "hr": (hr, None)}))["qtcf"]
    assert got == pytest.approx(float(oracles.qtcf(qt, hr=hr)), abs=1.0)


@given(gen.qt_ms, st.integers(300, 2000))
def test_qtcf_from_rr_interval_wins_over_heart_rate(qt, rr):
    with_rr = by_key(derive.compute({"qt": (qt, "ms"), "rr": (rr, "ms"), "hr": (30, None)}))["qtcf"]
    assert with_rr == pytest.approx(float(oracles.qtcf(qt, rr=rr)), abs=1.0)


@given(gen.qt_ms)
def test_qtcf_at_sixty_beats_is_the_qt_itself(qt):
    assert by_key(derive.compute({"qt": (qt, "ms"), "hr": (60, None)}))["qtcf"] == qt


@given(gen.creatinine, gen.birth_years, st.sampled_from(["Female", "Male"]))
def test_egfr(creatinine, birth_year, sex):
    got = by_key(derive.compute({"creat": (creatinine, "mg/dL")}, birth_year=birth_year, sex=sex, year=2026))
    expected = oracles.egfr_ckd_epi_2021(creatinine, 2026 - birth_year, sex)
    assert got["egfr"] == pytest.approx(float(expected), abs=1.0)


@given(gen.creatinine, gen.birth_years, st.sampled_from(["Other", "Unknown", None, "female", ""]))
def test_egfr_needs_a_sex_the_equation_knows(creatinine, birth_year, sex):
    assert "egfr" not in by_key(derive.compute({"creat": (creatinine, None)}, birth_year=birth_year, sex=sex, year=2026))


@given(gen.creatinine, gen.birth_years, st.sampled_from(["Female", "Male"]), st.floats(1.05, 3))
def test_egfr_falls_as_creatinine_rises(creatinine, birth_year, sex, factor):
    def egfr(c):
        return by_key(derive.compute({"creat": (c, None)}, birth_year=birth_year, sex=sex, year=2026))["egfr"]
    assert egfr(creatinine * factor) <= egfr(creatinine)


@given(gen.birth_years, st.integers(2009, 2030))
def test_age_at_consent_is_the_difference_in_years(birth_year, consent_year):
    got = by_key(derive.compute({"birth_year": (birth_year, None), "consent_date": (consent_year, None)}))
    assert got["age_at_consent"] == consent_year - birth_year


@given(st.dictionaries(st.sampled_from(list(derive.INPUTS)), st.tuples(gen.positive, st.none()), max_size=6))
def test_compute_never_fails_and_only_returns_known_quantities(values):
    out = derive.compute(values, birth_year=1970, sex="Female", year=2026)
    assert {d.key for d in out} <= set(derive.DERIVED)
    assert all(math.isfinite(d.value) for d in out)
    assert len({d.key for d in out}) == len(out)


@given(st.dictionaries(st.sampled_from(["weight", "height", "sbp", "dbp", "qt", "hr"]),
                       st.integers(40, 250), max_size=6))
def test_compute_agrees_with_the_oracle_on_which_quantities_exist(values):
    got = {d.key for d in derive.compute({k: (float(v), None) for k, v in values.items()})}
    assert got == set(oracles.derived(values))


class Reading:
    def __init__(self, field_name, value, repeat_num=1):
        self.field_name, self.value, self.repeat_num = field_name, value, repeat_num


FIELDS = {
    "Weight": builders.number("Weight", 2, 300, "kg"),
    "Height": builders.number("Height", 50, 250, "cm"),
    "BMI": builders.number("BMI", 10, 80, "kg/m2"),
}


@given(gen.weights_kg, gen.heights_cm)
def test_check_accepts_the_computed_value(weight, height):
    bmi = float(oracles.bmi(weight, height))
    errors = derive.check(FIELDS, [Reading("Weight", weight), Reading("Height", height), Reading("BMI", bmi)])
    assert errors == {}


@given(gen.weights_kg, gen.heights_cm, st.floats(0.5, 30), st.sampled_from([-1, 1]))
def test_check_refuses_a_value_beyond_the_tolerance(weight, height, off, sign):
    bmi = float(oracles.bmi(weight, height)) + sign * off
    errors = derive.check(FIELDS, [Reading("Weight", weight), Reading("Height", height), Reading("BMI", bmi)])
    assert list(errors) == ["BMI#1"] and errors["BMI#1"].startswith("BMI from")


@given(gen.weights_kg, gen.heights_cm, st.floats(-0.09, 0.09))
def test_check_allows_rounding_noise(weight, height, noise):
    bmi = float(oracles.bmi(weight, height)) + noise
    assert derive.check(FIELDS, [Reading("Weight", weight), Reading("Height", height), Reading("BMI", bmi)]) == {}


@given(gen.weights_kg, st.floats(5, 200))
def test_check_says_nothing_without_all_inputs(weight, bmi):
    assert derive.check(FIELDS, [Reading("Weight", weight), Reading("BMI", bmi)]) == {}


@branch.skip_unless(branch.has(derive, "unit_factor"), "derive.unit_factor")
@given(st.sampled_from(list(derive.TOLERANCE)), st.sampled_from([None, "", "ms", "mmHg", "kPa", "s", "furlongs"]))
def test_unit_factor_is_positive_or_unknown(key, unit):
    f = derive.unit_factor(key, unit)
    assert f is None or f > 0
    if not unit:
        assert f == 1.0
